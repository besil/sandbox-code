#!/usr/bin/env python3
"""Entrypoint for sandbox-code. The implementation lives in the sandboxcode package."""

import sys

from sandboxcode.cli import main

if __name__ == "__main__":
    sys.exit(main())
