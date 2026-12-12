from __future__ import annotations

import os
import sys

from bricklib_cli.tool import BricklibCli


def main() -> int:
    """
    Console-script entry point for ``brickcli``.
    """
    return BricklibCli.run(sys.argv[1:], dict(os.environ))
