"""``python -m curator`` 入口，等价于 ``curator`` 命令行。"""

from __future__ import annotations

import sys

from curator.cli import main

if __name__ == "__main__":
    sys.exit(main())
