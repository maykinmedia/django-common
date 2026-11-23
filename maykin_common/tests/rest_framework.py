import inspect
import logging
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from typing import NamedTuple, assert_never
from unittest import SkipTest

from django.conf import settings
from django.db.models import Model
from django.test import TestCase
from django.urls import NoReverseMatch, URLPattern, URLResolver, reverse
from django.utils.module_loading import import_string

from factory.django import DjangoModelFactory
from rest_framework import status
from rest_framework.generics import GenericAPIView

from maykin_common.checks import get_subclasses

logger = logging.getLogger(__name__)


def _get_drf_views(
    project_name: str,
    url_patterns: Iterable[URLResolver | URLPattern],
    namespace: str | None = None,
    excluded_url_patterns: Collection[str] | None = None,
) -> Mapping[str, type[GenericAPIView]]:
    endpoint_results: dict[str, type[GenericAPIView]] = {}
    _excluded_url_patterns = excluded_url_patterns or []

    for pattern in url_patterns:
        match pattern:
            case URLPattern():
                assert isinstance(pattern.lookup_str, str)
                # filter only on project endpoints
                is_project_endpoint = pattern.lookup_str.startswith(project_name)
                if not all((is_project_endpoint, _is_detail_endpoint(pattern))):
                    continue

                url_pattern_name = (
                    pattern.name if not namespace else f"{namespace}:{pattern.name}"
                )
                assert url_pattern_name
                if url_pattern_name in _excluded_url_patterns:
                    continue

                endpoint_results[url_pattern_name] = import_string(pattern.lookup_str)
            case URLResolver():
                current_namespace = pattern.namespace or pattern.app_name
                _namespace: str | None = None
                match (namespace, current_namespace):
                    case str(), str():
                        _namespace = f"{namespace}:{current_namespace}"
                    case str(), None:
                        _namespace = namespace
                    case None, str():
                        _namespace = current_namespace
                    case None, None:
                        _namespace = None
                    case _:  # pragma: no cover
                        assert_never((namespace, current_namespace))

                endpoint_results.update(
                    **_get_drf_views(
                        project_name,
                        pattern.url_patterns,
                        namespace=_namespace,
                        excluded_url_patterns=_excluded_url_patterns,
                    )
                )
            case _:  # pragma: no cover
                assert_never(pattern)

    return endpoint_results


def _is_detail_endpoint(pattern: URLPattern) -> bool:
    try:
        view_class = import_string(pattern.lookup_str)
    except ImportError:
        logger.debug(
            "unable_to_import_view_class", extra={"pattern": pattern.lookup_str}
        )
        return False

    # Class based views and a GenericAPIView subclass is required to lookup
    # the view's model and use it's lookup_field property.
    if not inspect.isclass(view_class) or not issubclass(view_class, GenericAPIView):
        return False

    view_methods = [name for name, value in inspect.getmembers(view_class)]
    has_detail_action = "retrieve" in view_methods
    return has_detail_action and not (pattern.name and pattern.name.endswith("list"))


class NoModelFound(Exception): ...


# TODO: add fallback methods to determine the model?
def _get_view_model(view_class: type[GenericAPIView]) -> type[Model]:
    """
    Returns the model that is assosiated with a class based view.
    """
    view = view_class()
    try:
        serializer_class = view.get_serializer_class()
        return serializer_class.Meta.model
    except Exception as e:
        raise NoModelFound from e


# TODO: implement multiple view kwargs (support NestedViewSets)?
# TODO: add support for custom ViewSet actions
def _get_view_kwargs(
    view_class: type[GenericAPIView],
    instance: Model,
) -> dict[str, str | int]:
    """
    Tries to return a views keyword arguments that are required to construct a
    valid URL.
    """
    lookup_field: str | None = view_class.lookup_field
    lookup_value = getattr(instance, lookup_field, None) if lookup_field else None
    if not all((lookup_field, lookup_value)):
        raise NoReverseMatch("Unable to determine lookup value from view")
    assert lookup_value
    return {(view_class.lookup_url_kwarg or lookup_field): lookup_value}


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
    views = _get_drf_views(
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
            model = _get_view_model(view_class)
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
            view_kwargs = _get_view_kwargs(view_class, instance)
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
