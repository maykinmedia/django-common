from typing import NotRequired, Required, TypedDict


class Tag(TypedDict, total=False):
    name: Required[str]
    description: str


class Operation(TypedDict, total=False):
    tags: list[str]


class Schema(TypedDict, total=False):
    paths: dict[str, dict[str, Operation]]
    tags: NotRequired[list[Tag]]
