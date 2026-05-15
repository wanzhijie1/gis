# -*- coding: utf-8 -*-
"""
从上级目录的 wind_farm_optimization 同步到本包（排除 outputs、node_modules 等）。
在「长治gis」根目录执行: python changzhi-wind-farm/sync.py
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
WORKSPACE = HERE.parent
if not (WORKSPACE / "wind_farm_optimization").is_dir():
    WORKSPACE = Path.cwd()
SRC = WORKSPACE / "wind_farm_optimization"
DST = HERE / "wind_farm_optimization"

IGNORE = frozenset(
    {"node_modules", "__pycache__", ".pytest_cache", ".git", "outputs", ".venv", "venv"}
)


def should_skip(name: str) -> bool:
    return name in IGNORE or name.endswith(".egg-info")


def copy_tree(src: Path, dst: Path) -> None:
    if not src.is_dir():
        print(f"错误: 找不到源目录 {src}", file=sys.stderr)
        sys.exit(1)
    dst.mkdir(parents=True, exist_ok=True)
    for child in src.iterdir():
        if should_skip(child.name):
            continue
        t = dst / child.name
        if child.is_dir():
            copy_tree(child, t)
        else:
            shutil.copy2(child, t)


def main() -> None:
    if DST.exists():
        shutil.rmtree(DST)
    print(f"{SRC} -> {DST}")
    copy_tree(SRC, DST)
    for name in ("edited_wind-speed_100m.csv", "changzhi-edited.geojson"):
        p = WORKSPACE / name
        if p.is_file():
            shutil.copy2(p, HERE / name)
            print(f"已复制 {name}")
    print("同步完成。")


if __name__ == "__main__":
    main()
