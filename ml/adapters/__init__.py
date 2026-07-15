"""Adapters package: convert each data source into the shared ``RawProfile``.

    BaseAdapter       -- the abstract interface every source implements
    Twibot20Adapter   -- Twibot-20 dataset JSON -> RawProfile (+ label)
    ExtensionAdapter  -- live Chrome-extension capture -> RawProfile

The feature pipeline depends only on ``RawProfile`` and never on these classes,
keeping ingestion and modeling decoupled.
"""

from adapters.base_adapter import BaseAdapter
from adapters.extension_adapter import ExtensionAdapter
from adapters.twibot20_adapter import DEFAULT_CRAWL_DATE, Twibot20Adapter

__all__ = [
    "BaseAdapter",
    "ExtensionAdapter",
    "Twibot20Adapter",
    "DEFAULT_CRAWL_DATE",
]
