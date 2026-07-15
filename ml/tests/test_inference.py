"""Tests for the predictor and the native-messaging host framing/handling.

The end-to-end predictor tests require the trained model artifact; they skip
cleanly if it is absent so the suite still runs on a fresh checkout.
"""

from __future__ import annotations

import io
import json
import struct
from datetime import datetime, timezone
from pathlib import Path

import pytest

from inference import native_host
from inference.predictor import (
    IncompleteProfileError,
    missing_required_fields,
)
from schemas.raw_profile import Platform, Profile, RawProfile

_MODEL_PATH = Path(__file__).resolve().parent.parent / "models" / "random_forest.pkl"
_model_available = pytest.mark.skipif(
    not _MODEL_PATH.exists(), reason="trained model artifact not present"
)

_COMPLETE_CAPTURE = {
    "platform": "x",
    "extractedAt": "2026-07-15T08:43:02Z",
    "profile": {
        "username": "imVkohli", "displayName": "Virat Kohli",
        "bio": "A proud husband and father", "verified": True,
        "followers": "70.6M", "following": 59, "totalPosts": 2935,
        "listedCount": 4200, "defaultProfile": False,
        "defaultProfileImage": False,
        "accountCreatedAt": "2009-09-06T00:00:00Z",
    },
    "posts": [{"text": "back to back titles for the team"}],
}


# ----------------------------- completeness --------------------------------
def _profile(**overrides) -> RawProfile:
    defaults = dict(
        username="u", followers=1, following=1, total_posts=1, listed_count=1,
        account_created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    defaults.update(overrides)
    return RawProfile(
        platform=Platform.X,
        extracted_at=datetime(2021, 1, 1, tzinfo=timezone.utc),
        profile=Profile(**defaults),
    )


def test_missing_required_fields_flags_absent_values() -> None:
    assert missing_required_fields(_profile()) == []
    partial = _profile(followers=None, listed_count=None)
    assert set(missing_required_fields(partial)) == {"followers", "listed_count"}


# ------------------------- native framing round-trip -----------------------
def test_message_framing_round_trip() -> None:
    out = io.BytesIO()
    native_host.write_message(out, {"type": "classify", "n": 7})
    out.seek(0)
    assert native_host.read_message(out) == {"type": "classify", "n": 7}


def test_read_message_returns_none_at_eof() -> None:
    assert native_host.read_message(io.BytesIO(b"")) is None
    # Truncated body (declares 100 bytes, provides none) -> None, not a crash.
    truncated = io.BytesIO(struct.pack("=I", 100))
    assert native_host.read_message(truncated) is None


def test_write_message_prefixes_native_length() -> None:
    out = io.BytesIO()
    native_host.write_message(out, {"ok": True})
    raw = out.getvalue()
    (length,) = struct.unpack("=I", raw[:4])
    assert length == len(raw) - 4
    assert json.loads(raw[4:].decode("utf-8")) == {"ok": True}


# ------------------------------ handle() -----------------------------------
class _StubPredictor:
    """Minimal predictor double for handler tests."""

    def __init__(self, behavior: str) -> None:
        self._behavior = behavior

    def predict_capture(self, capture):
        from schemas.prediction import Label, Prediction

        if self._behavior == "incomplete":
            raise IncompleteProfileError(["followers"])
        if self._behavior == "boom":
            raise RuntimeError("model exploded")
        return Prediction(label=Label.HUMAN, fake_probability=0.1, threshold=0.5)


def test_handle_ping() -> None:
    assert native_host.handle(_StubPredictor("ok"), {"type": "ping"}) == {
        "ok": True, "pong": True
    }


def test_handle_unknown_type() -> None:
    result = native_host.handle(_StubPredictor("ok"), {"type": "nope"})
    assert result["ok"] is False and result["reason"] == "error"


def test_handle_classify_success() -> None:
    result = native_host.handle(
        _StubPredictor("ok"), {"type": "classify", "capture": {}}
    )
    assert result == {
        "ok": True, "label": "human", "fake_probability": 0.1,
        "threshold": 0.5, "model_version": None,
    }


def test_handle_classify_incomplete() -> None:
    result = native_host.handle(
        _StubPredictor("incomplete"), {"type": "classify", "capture": {}}
    )
    assert result == {"ok": False, "reason": "incomplete", "missing": ["followers"]}


def test_handle_classify_error_is_caught() -> None:
    result = native_host.handle(
        _StubPredictor("boom"), {"type": "classify", "capture": {}}
    )
    assert result["ok"] is False and result["reason"] == "error"


def test_handle_classify_missing_capture() -> None:
    result = native_host.handle(_StubPredictor("ok"), {"type": "classify"})
    assert result["ok"] is False and result["reason"] == "error"


# --------------------------- end-to-end predictor --------------------------
@_model_available
def test_predictor_classifies_known_human() -> None:
    from inference.predictor import Predictor

    prediction = Predictor(_MODEL_PATH).predict_capture(_COMPLETE_CAPTURE)
    assert prediction.label.value == "human"
    assert prediction.fake_probability < 0.5


@_model_available
def test_predictor_rejects_incomplete_capture() -> None:
    from inference.predictor import Predictor

    incomplete = json.loads(json.dumps(_COMPLETE_CAPTURE))
    incomplete["profile"]["followers"] = None
    incomplete["profile"]["totalPosts"] = None
    with pytest.raises(IncompleteProfileError):
        Predictor(_MODEL_PATH).predict_capture(incomplete)
