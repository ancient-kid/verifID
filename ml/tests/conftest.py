"""Pytest bootstrap: make the ``ml/`` directory the import root.

This lets tests and modules use absolute imports rooted at the ml source tree
(``from registry... import``, ``from schemas... import``) regardless of the
directory pytest is launched from.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ML_ROOT = Path(__file__).resolve().parent.parent
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))
