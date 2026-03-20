"""
weaknet-dl 包入口点
支持 python -m weaknet_dl 运行
"""

import sys
from .cli import main

if __name__ == "__main__":
    sys.exit(main())
