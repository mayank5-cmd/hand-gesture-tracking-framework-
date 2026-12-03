"""Input backends (how gestures affect the outside world)."""

from .base import InputBackend
from .null import NullInputBackend

__all__ = ["InputBackend", "NullInputBackend"]


def create_backend(name: str = "auto", verbose: bool = False) -> InputBackend:
    """Factory used by the CLI.

    ``name`` may be ``"windows"``, ``"null"``/``"dry-run"`` or ``"auto"``.
    """
    name = name.lower()
    if name in ("null", "dry-run", "dryrun", "debug"):
        return NullInputBackend(verbose=verbose)
    if name in ("auto", "windows", "win32"):
        if name == "windows" and __import__("os").name != "nt":
            raise RuntimeError("Windows backend requested on a non-Windows system")
        try:
            from .windows import WindowsInputBackend

            return WindowsInputBackend()
        except (ImportError, OSError):
            if name == "windows":
                raise
            return NullInputBackend(verbose=verbose)
    raise ValueError(f"Unknown input backend: {name!r}")
