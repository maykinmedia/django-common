import factory

from testapp.models import Author, Book, Episode, Genre, Movie, Publisher, Show


class GenreFactory(factory.django.DjangoModelFactory):
    name = factory.Faker("name")

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Genre


class AuthorFactory(factory.django.DjangoModelFactory):
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Author


class PublisherFactory(factory.django.DjangoModelFactory):
    name = factory.Faker("name")

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Publisher


class BookFactory(factory.django.DjangoModelFactory):
    title = factory.Faker("name")
    price = factory.Faker("pyint")
    author = factory.SubFactory(AuthorFactory)
    publisher = factory.SubFactory(PublisherFactory)

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Book


class MovieFactory(factory.django.DjangoModelFactory):
    title = factory.Faker("name")
    price = factory.Faker("pyint")
    publisher = factory.SubFactory(PublisherFactory)

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Movie


class ShowFactory(factory.django.DjangoModelFactory):
    title = factory.Faker("name")
    price = factory.Faker("pyint")
    publisher = factory.SubFactory(PublisherFactory)

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Show


class EpisodeFactory(factory.django.DjangoModelFactory):
    title = factory.Faker("name")
    show = factory.SubFactory(ShowFactory)

    class Meta:  # pyright:ignore[reportIncompatibleVariableOverride]
        model = Episode
