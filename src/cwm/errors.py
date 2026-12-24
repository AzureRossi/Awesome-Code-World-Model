import sys
from typing import NoReturn


class CwmError(ValueError):
    """Expected input or operational error suitable for CLI output."""


def fail(message: str, code: int = 2) -> NoReturn:
    print(message, file=sys.stderr)
    raise SystemExit(code)
