"""从 web-visualization/src/data.js 拆出 geoAndParams.js（在首次拆分或合并冲突时运行）。"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SRC = ROOT / "outputs" / "run_20260204_172049" / "web-visualization" / "src" / "data.js"


def main() -> None:
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SRC
    if not p.is_file():
        raise SystemExit(f"找不到: {p}")
    t = p.read_text(encoding="utf-8")
    i = t.find("// 接入站数据")
    j = t.find("// 计算统计数据")
    if i < 0 or j < 0 or j <= i:
        raise SystemExit("data.js 中未找到预期分段标记")
    geo = t[i:j].strip() + "\n"
    out = p.parent / "geoAndParams.js"
    out.write_text(geo, encoding="utf-8")
    print(f"已写入: {out}")


if __name__ == "__main__":
    main()
