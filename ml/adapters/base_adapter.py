"""The adapter interface: any source becomes a ``RawProfile`` through this.

An adapter is the *only* place that knows the shape of a specific data source.
Everything downstream (the feature pipeline, training, inference) consumes
``RawProfile`` and is oblivious to where it came from. Adding a new source in a
later phase (e.g. Reddit) means adding one ``BaseAdapter`` subclass and nothing
else — the Open/Closed principle applied to data ingestion.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Mapping
from typing import Any

from schemas.raw_profile import Platform, RawProfile

__all__ = ["BaseAdapter"]


class BaseAdapter(ABC):
    """Convert a single source record into the shared ``RawProfile`` schema.

    Subclasses implement exactly one responsibility: mapping their source's
    field layout onto ``RawProfile``. They must not compute features, subsample
    posts, or apply any modeling logic — those belong to later stages.
    """

    @property
    @abstractmethod
    def platform(self) -> Platform:
        """Return the platform this adapter produces profiles for."""
        raise NotImplementedError

    @abstractmethod
    def adapt(self, record: Mapping[str, Any]) -> RawProfile:
        """Convert one source record into a ``RawProfile``.

        Args:
            record: A single source record (one dataset entry or one live
                extension capture).

        Returns:
            The equivalent ``RawProfile``.

        Raises:
            ValueError: If the record is too malformed to represent.
        """
        raise NotImplementedError

    def adapt_many(self, records: list[Mapping[str, Any]]) -> list[RawProfile]:
        """Convert a batch of records, preserving order.

        Args:
            records: Source records to convert.

        Returns:
            The converted ``RawProfile`` list, one per input record.
        """
        return [self.adapt(record) for record in records]
