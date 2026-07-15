"""Chrome Native Messaging host: stdin/stdout bridge to the predictor.

Chrome launches this process and exchanges length-prefixed JSON messages over
stdio: each message is a 4-byte native-order unsigned length followed by that
many UTF-8 JSON bytes. This host reads a capture, runs it through the
:class:`~inference.predictor.Predictor`, and writes back a verdict.

Run standalone with ``--selftest`` to verify the model loads and a sample
capture classifies without needing Chrome.
"""

from __future__ import annotations

import json
import struct
import sys
from pathlib import Path
from typing import Any, BinaryIO

# Make the ml/ source root importable when launched directly by Chrome.
_ML_ROOT = Path(__file__).resolve().parent.parent
if str(_ML_ROOT) not in sys.path:
    sys.path.insert(0, str(_ML_ROOT))

from inference.predictor import IncompleteProfileError, Predictor  # noqa: E402

MODEL_PATH = _ML_ROOT / "models" / "random_forest.pkl"
_LENGTH_PREFIX = "=I"  # native byte order, 4-byte unsigned int
_LENGTH_BYTES = 4


def read_message(stream: BinaryIO) -> dict[str, Any] | None:
    """Read one length-prefixed JSON message from a binary stream.

    Args:
        stream: A binary input stream (Chrome's stdin).

    Returns:
        The decoded message, or ``None`` at end of stream.
    """
    header = stream.read(_LENGTH_BYTES)
    if len(header) < _LENGTH_BYTES:
        return None
    (length,) = struct.unpack(_LENGTH_PREFIX, header)
    body = stream.read(length)
    if len(body) < length:
        return None
    return json.loads(body.decode("utf-8"))


def write_message(stream: BinaryIO, message: dict[str, Any]) -> None:
    """Write one length-prefixed JSON message to a binary stream.

    Args:
        stream: A binary output stream (Chrome's stdout).
        message: The JSON-serializable message to send.
    """
    encoded = json.dumps(message).encode("utf-8")
    stream.write(struct.pack(_LENGTH_PREFIX, len(encoded)))
    stream.write(encoded)
    stream.flush()


def handle(predictor: Predictor, message: dict[str, Any]) -> dict[str, Any]:
    """Produce a response for one request message.

    Args:
        predictor: The loaded predictor.
        message: The request. Supported types: ``"ping"`` and ``"classify"``
            (with a ``"capture"`` RawProfile payload).

    Returns:
        A response dict. Always includes ``"ok"``; on failure includes a
        ``"reason"`` of ``"incomplete"`` or ``"error"``.
    """
    kind = message.get("type")
    if kind == "ping":
        return {"ok": True, "pong": True}
    if kind != "classify":
        return {"ok": False, "reason": "error", "error": f"unknown type: {kind!r}"}

    capture = message.get("capture")
    if not isinstance(capture, dict):
        return {"ok": False, "reason": "error", "error": "missing 'capture' object"}

    try:
        prediction = predictor.predict_capture(capture)
    except IncompleteProfileError as exc:
        return {"ok": False, "reason": "incomplete", "missing": exc.missing}
    except Exception as exc:  # defensive: never crash the host on one bad message
        return {"ok": False, "reason": "error", "error": str(exc)}

    return {
        "ok": True,
        "label": prediction.label.value,
        "fake_probability": round(prediction.fake_probability, 4),
        "threshold": prediction.threshold,
        "model_version": prediction.model_version,
    }


def _set_binary_stdio() -> None:
    """Put stdin/stdout into binary mode on Windows to protect the framing.

    Without this, Windows text mode would translate ``\\n`` to ``\\r\\n`` and
    corrupt the binary length prefixes.
    """
    if sys.platform == "win32":
        import msvcrt
        import os

        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)


def serve() -> None:
    """Run the native-messaging loop until Chrome closes the stream."""
    _set_binary_stdio()
    stdin, stdout = sys.stdin.buffer, sys.stdout.buffer
    predictor: Predictor | None = None

    while True:
        message = read_message(stdin)
        if message is None:
            break
        try:
            if predictor is None:
                predictor = Predictor(MODEL_PATH)
            response = handle(predictor, message)
        except Exception as exc:  # model load failure, etc.
            response = {"ok": False, "reason": "error", "error": str(exc)}
        write_message(stdout, response)


def _selftest() -> int:
    """Load the model and classify a sample capture; print the verdict.

    Returns:
        Process exit code (0 on success).
    """
    sample = {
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
    predictor = Predictor(MODEL_PATH)
    print(handle(predictor, {"type": "classify", "capture": sample}))
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        raise SystemExit(_selftest())
    serve()
