"""A window over the newest items of a list that lives in dumb-db."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Page[T]:
    items: list[T]
    limit: int
    has_more: bool
