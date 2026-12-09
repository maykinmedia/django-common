import logging
from collections.abc import Callable, Sequence
from typing import NamedTuple
from unittest import SkipTest

from django.conf import settings
from django.db.models import Model
from django.test import TestCase
from django.urls import NoReverseMatch, reverse

from factory.django import DjangoModelFactory
from rest_framework import status
from rest_framework.generics import GenericAPIView

from maykin_common.checks import get_subclasses
from maykin_common.rest_framework import (
    NoModelFound,
    get_drf_views,
    get_view_kwargs,
    get_view_model,
)

logger = logging.getLogger(__name__)


class NoFactoryFound(Exception): ...


def _get_model_factory[T: Model](model_class: type[T]) -> type[DjangoModelFactory[T]]:
    factories = get_subclasses(DjangoModelFactory)

    factory = None
    for _factory in factories:
        if _factory._meta.model != model_class:  # pyright:ignore[reportGeneralTypeIssues, reportAttributeAccessIssue]
            continue

        factory = _factory
        break

    if not factory:
        raise NoFactoryFound(f"Unable to find factory for model {model_class}")
    return factory


class EndpointResult(NamedTuple):
    view_class: type[GenericAPIView]
    url_pattern_name: str
    constructed_url: str


def _get_endpoints(
    url_conf: str | None = None,
    excluded_url_patterns: Sequence[str] | None = None,
    get_factory_function: Callable[[type[DjangoModelFactory]], Model] | None = None,
) -> list[EndpointResult]:
    _url_conf = __import__(url_conf or settings.ROOT_URLCONF, {}, {}, [""])
    project_name = (url_conf or settings.ROOT_URLCONF).split(".")[0]
    _excluded_url_patterns = excluded_url_patterns or []
    views = get_drf_views(
        project_name,
        _url_conf.urlpatterns,
        excluded_url_patterns=_excluded_url_patterns,
    )

    logger.debug(
        "project_drf_endpoints_collected", extra={"endpoint_count": len(views)}
    )

    endpoints = []
    for url_pattern, view_class in views.items():
        try:
            model = get_view_model(view_class)
            factory = _get_model_factory(model)
        except NoModelFound:
            logger.debug(
                "unable_to_determine_model_from_view",
                extra={
                    "view": repr(view_class),
                    "pattern": url_pattern,
                },
            )
            continue
        except NoFactoryFound:
            logger.debug(
                "unable_to_determine_factory_from_model",
                extra={
                    "view": repr(view_class),
                    "pattern": url_pattern,
                },
            )
            continue

        if get_factory_function:
            _get_factory_function = get_factory_function
        else:
            _get_factory_function = lambda _factory: _factory.create()  # noqa: E731  # pragma: no cover
        instance = _get_factory_function(factory)
        try:
            view_kwargs = get_view_kwargs(view_class, instance)
            url = reverse(url_pattern, kwargs=view_kwargs)
        except NoReverseMatch:
            url = None
        if not url:
            logger.debug(
                "unable_to_construct_url_for_view",
                extra={
                    "view": repr(view_class),
                    "pattern": url_pattern,
                },
            )
            continue

        endpoints.append(
            EndpointResult(
                view_class=view_class, url_pattern_name=url_pattern, constructed_url=url
            )
        )

    logger.debug(
        "project_drf_endpoints_collected_with_constructed_urls",
        extra={"endpoint_result_count": len(endpoints)},
    )

    return endpoints


class APIPermissionsTests(TestCase):  # pragma: no cover
    """
    A TestCase that asserts that all GenericAPIView subclassed views in the project
    (registered in an url pattern), which we can construct an URL for, are not
    accessible for users without permissions or anonymous users.
    """

    # Used to create an user for the permissionless user test. This attribute is
    # required to be set.
    user_factory_class: type[DjangoModelFactory]

    # Allows URL patterns to be excluded from the tests. Can be used for endpoints
    # that are supposed to be public or accessible for users without any permission.
    excluded_url_patterns: Sequence[str] | None = None

    # Setting the urlconf will only run the testcase for the configured value.
    # Can be used to only run the testcase for certain urlconfs.
    urlconf: str | None = None

    @classmethod
    def setUpClass(cls) -> None:
        if cls is APIPermissionsTests:
            raise SkipTest("Skip running abstract testcase class")
        super().setUpClass()

        assert cls.user_factory_class, "Unable to determine user factory class!"

    def test_permissionless_user(self):
        """
        Asserts that a permissionless user cannot access views (either through GET
        or POST requests) that are supposed to have a permission check set.
        """

        endpoints = _get_endpoints(
            url_conf=self.urlconf, excluded_url_patterns=self.excluded_url_patterns
        )

        for endpoint in endpoints:
            with self.subTest(
                url=endpoint.constructed_url,
                view_class=endpoint.view_class,
                url_pattern=endpoint.url_pattern_name,
            ):
                self.client.force_login(self.user_factory_class.create())
                with self.subTest(method="get"):
                    response = self.client.get(endpoint.constructed_url)
                    self.assertIn(
                        response.status_code,
                        (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED),
                        "Response did not return the expected status code.",
                    )

                with self.subTest(method="post"):
                    response = self.client.post(endpoint.constructed_url)
                    self.assertIn(
                        response.status_code,
                        (status.HTTP_403_FORBIDDEN, status.HTTP_405_METHOD_NOT_ALLOWED),
                        "Response did not return the expected status code.",
                    )

    def test_anonymous_user(self):
        """
        Asserts that a anonymous user cannot access views (either through GET
        or POST requests) that are supposed to have a permission check set.
        """

        endpoints = _get_endpoints(
            url_conf=self.urlconf, excluded_url_patterns=self.excluded_url_patterns
        )

        for endpoint in endpoints:
            with self.subTest(
                url=endpoint.constructed_url,
                view_class=endpoint.view_class,
                url_pattern=endpoint.url_pattern_name,
            ):
                with self.subTest(method="get"):
                    response = self.client.get(endpoint.constructed_url)
                    self.assertIn(
                        response.status_code,
                        (
                            status.HTTP_401_UNAUTHORIZED,
                            status.HTTP_405_METHOD_NOT_ALLOWED,
                        ),
                        "Response did not return the expected status code.",
                    )

                with self.subTest(method="post"):
                    response = self.client.post(endpoint.constructed_url)
                    self.assertIn(
                        response.status_code,
                        (
                            status.HTTP_401_UNAUTHORIZED,
                            status.HTTP_405_METHOD_NOT_ALLOWED,
                        ),
                        "Response did not return the expected status code.",
                    )
