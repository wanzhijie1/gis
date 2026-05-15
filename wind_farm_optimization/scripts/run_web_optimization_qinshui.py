"""
供 Web 前端调用的命令行入口（沁水县版本）：
运行与 main_qinshui.py 相同的优化管线，将 farms/turbines 写入 JSON 文件。

与长治市版本（run_web_optimization.py）逻辑完全一致，区别：
1. 使用沁水县接入站 (QINGSHUI_SUBSTATIONS)
2. 使用沁水县 GeoJSON (qinshui.geojson) 作为可选区域
3. 输出目录为 outputs_qinshui

用法:
  python scripts/run_web_optimization_qinshui.py --input path/to/data.csv --output-json out.json \
      --num-farms 3 --turbines-per-farm 8 [--site-method simple|nsga2]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.params import QINGSHUI_SUBSTATIONS
from main import WindFarmOptimizationPipeline
from src.web_viz_export import build_payload, export_for_react_app


def main() -> int:
    ap = argparse.ArgumentParser(description="运行沁水县风电优化并导出 Web 用 JSON")
    ap.add_argument("--input", required=True, help="风速 CSV 路径")
    ap.add_argument("--output-json", required=True, help="写入 farms/turbines 的 JSON 路径")
    ap.add_argument("--num-farms", type=int, default=3, help="风电场数量")
    ap.add_argument("--turbines-per-farm", type=int, default=8, help="每场风机台数")
    ap.add_argument(
        "--site-method",
        default="simple",
        choices=("simple", "nsga2"),
        help="选址算法：与 SiteSelectionOptimizer 一致",
    )
    ap.add_argument("--layout-population", type=int, default=100)
    ap.add_argument("--layout-iterations", type=int, default=300)
    args = ap.parse_args()

    inp = Path(args.input)
    if not inp.is_file():
        print(f"错误: 找不到输入文件: {inp}", file=sys.stderr)
        return 2

    out_path = Path(args.output_json)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        pipeline = WindFarmOptimizationPipeline(
            input_data_path=str(inp.resolve()),
            output_dir="outputs_qinshui",
            num_farms=args.num_farms,
            turbines_per_farm=args.turbines_per_farm,
            optional_area_geojson=str(PROJECT_ROOT.parent / "qinshui.geojson"),
            substations=QINGSHUI_SUBSTATIONS,
        )
        pipeline.run(
            site_method=args.site_method,
            layout_population=args.layout_population,
            layout_iterations=args.layout_iterations,
            skip_visualization=True,
        )
        payload = build_payload(pipeline.layout_results)
        export_for_react_app(pipeline.run_dir, pipeline.layout_results, write_json=True)
        out_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    except Exception as e:
        print(f"优化失败: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc(file=sys.stderr)
        return 1

    print(f"OK: {out_path}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
