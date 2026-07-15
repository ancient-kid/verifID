"""Register (or remove) the VerifID native-messaging host with Chrome.

Chrome finds a native host via a manifest file whose location is recorded in the
registry (Windows) under
``HKCU\\Software\\Google\\Chrome\\NativeMessagingHosts\\<host name>``. The
manifest lists the launcher to execute and the extension origins allowed to talk
to it.

Usage (from the ml/ directory, using the project venv python):

    python -m inference.register_host --extension-id <YOUR_UNPACKED_EXTENSION_ID>
    python -m inference.register_host --unregister

Find the extension id at chrome://extensions with Developer mode enabled, after
loading the ``extension/`` folder unpacked.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HOST_NAME = "com.verifid.predictor"
_ML_ROOT = Path(__file__).resolve().parent.parent
_HOST_SCRIPT = _ML_ROOT / "inference" / "native_host.py"
_LAUNCHER = _ML_ROOT / "inference" / "verifid_host.bat"
_MANIFEST = _ML_ROOT / "inference" / f"{HOST_NAME}.json"


def _venv_python() -> Path:
    """Return the interpreter that should run the host.

    Prefers the project venv (which owns the model's sklearn version); falls
    back to the current interpreter.

    Returns:
        Path to the Python executable to launch.
    """
    candidate = _ML_ROOT / "venv" / "Scripts" / "python.exe"
    return candidate if candidate.exists() else Path(sys.executable)


def _write_launcher() -> Path:
    """Write the Windows launcher batch file that runs the host script.

    Chrome invokes the launcher with extra arguments (which the host ignores).

    Returns:
        Path to the written launcher.
    """
    content = (
        "@echo off\r\n"
        f'"{_venv_python()}" "{_HOST_SCRIPT}" %*\r\n'
    )
    _LAUNCHER.write_text(content, encoding="utf-8")
    return _LAUNCHER


def _write_manifest(extension_id: str) -> Path:
    """Write the native-messaging host manifest.

    Args:
        extension_id: The unpacked extension's id, allowed to call the host.

    Returns:
        Path to the written manifest.
    """
    manifest = {
        "name": HOST_NAME,
        "description": "VerifID fake-account predictor",
        "path": str(_LAUNCHER),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{extension_id}/"],
    }
    _MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return _MANIFEST


def _registry_key():
    """Open/create the Chrome native-messaging-hosts registry key for this host.

    Returns:
        An open ``winreg`` key handle for ``HKCU\\...\\<HOST_NAME>``.
    """
    import winreg

    path = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    return winreg.CreateKey(winreg.HKEY_CURRENT_USER, path)


def register(extension_id: str) -> None:
    """Write the launcher + manifest and point the registry at the manifest.

    Args:
        extension_id: The unpacked extension's id.
    """
    import winreg

    _write_launcher()
    manifest_path = _write_manifest(extension_id)
    with _registry_key() as key:
        winreg.SetValueEx(key, None, 0, winreg.REG_SZ, str(manifest_path))
    print(f"Registered {HOST_NAME}")
    print(f"  launcher: {_LAUNCHER}")
    print(f"  manifest: {manifest_path}")
    print(f"  allowed : chrome-extension://{extension_id}/")


def unregister() -> None:
    """Remove the registry key (leaves the manifest/launcher files in place)."""
    import winreg

    path = rf"Software\Google\Chrome\NativeMessagingHosts\{HOST_NAME}"
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        print(f"Unregistered {HOST_NAME}")
    except FileNotFoundError:
        print(f"{HOST_NAME} was not registered")


def main(argv: list[str] | None = None) -> int:
    """CLI entry point.

    Args:
        argv: Optional argument list (defaults to ``sys.argv``).

    Returns:
        Process exit code.
    """
    parser = argparse.ArgumentParser(description="Register the VerifID native host.")
    parser.add_argument("--extension-id", help="Unpacked extension id to allow.")
    parser.add_argument(
        "--unregister", action="store_true", help="Remove the registry entry."
    )
    args = parser.parse_args(argv)

    if args.unregister:
        unregister()
        return 0
    if not args.extension_id:
        parser.error("--extension-id is required unless --unregister is given")
    register(args.extension_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
