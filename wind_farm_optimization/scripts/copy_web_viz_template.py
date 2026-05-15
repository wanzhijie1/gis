"""将 outputs/run_20260204_172049/web-visualization 复制到项目根 web-visualization（无 node_modules）。"""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "outputs" / "run_20260204_172049" / "web-visualization"
DST = ROOT / "web-visualization"


def main() -> None:
    if not (SRC / "package.json").is_file():
        raise SystemExit(f"源目录不存在或无效: {SRC}")
    if (DST / "package.json").is_file():
        print(f"已存在，跳过: {DST}")
        return
    shutil.copytree(
        SRC,
        DST,
        ignore=shutil.ignore_patterns("node_modules", "dist"),
        dirs_exist_ok=True,
    )
    print(f"已复制: {SRC} -> {DST}")


if __name__ == "__main__":
    main()
