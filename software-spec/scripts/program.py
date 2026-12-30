"""Portable entry point for Software Spec project commands."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "init-repository"))
from software_spec import main

if __name__ == "__main__":
    if sys.argv[1:2] != ["spec"]:
        raise SystemExit("用法　python3 -B program.py spec 项目根目录 操作 [参数]\n查看帮助　python3 -B program.py spec --help")
    main(sys.argv[2:])
