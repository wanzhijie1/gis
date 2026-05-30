"""
将一次优化运行结果导出为 web-visualization（React）所需的 src/generatedData.js。

正式可视化界面来源：outputs/run_20260204_172049/web-visualization/
（React + Vite + Ant Design + Leaflet），数据原为手写于 data.js。
本模块仅覆盖「风电场 + 风机」动态结果；边界 GeoJSON 等见 geoAndParams.js。
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.params import ECONOMIC, TURBINE_5MW, TURBINE_6MW


def _ensure_web_viz_dir(project_root: Path) -> Path:
    """优先使用 wind_farm_optimization/web-visualization，否则从旧输出目录复制一份。"""
    preferred = project_root / "web-visualization"
    if (preferred / "package.json").is_file():
        return preferred
    legacy = project_root / "outputs" / "run_20260204_172049" / "web-visualization"
    if (legacy / "package.json").is_file():
        if not preferred.exists():
            shutil.copytree(
                legacy,
                preferred,
                ignore=shutil.ignore_patterns("node_modules", "dist"),
                dirs_exist_ok=True,
            )
        return preferred
    raise FileNotFoundError(
        f"未找到 React 前端：请在 {preferred} 放置 web-visualization 项目"
        f"（可从 outputs/run_20260204_172049/web-visualization 复制）。"
    )


def _estimate_investment_million(
    num_turbines: int, total_capacity_kw: float, transmission_distance_km: float
) -> float:
    inv = (
        ECONOMIC.turbine_cost_per_unit * num_turbines
        + ECONOMIC.transmission_cost_per_km_kw
        * transmission_distance_km
        * total_capacity_kw
    )
    return round(inv / 10000.0, 2)


def build_payload(layout_results: List[Dict[str, Any]]) -> Dict[str, Any]:
    """由 main 中的 layout_results 列表构造与前端一致的 farms / turbines 结构。"""
    farms: List[Dict[str, Any]] = []
    turbines: Dict[int, List[Dict[str, Any]]] = {}

    for item in layout_results:
        farm = item["farm"]
        result = item["result"]
        cap_kw = result.total_power
        cap_mw = round(cap_kw / 1000.0, 2)
        # annual_energy 为 kWh，1 GWh = 1e6 kWh
        aep_gwh = round(result.annual_energy / 1e6, 4)
        if farm.avg_wind_speed < 10:
            model = TURBINE_5MW.model
        else:
            model = TURBINE_6MW.model
        cost_unit = 1300

        total_inv = _estimate_investment_million(
            len(result.turbine_positions), cap_kw, farm.avg_distance
        )

        farms.append(
            {
                "id": int(farm.id),
                "center_lat": float(farm.center_lat),
                "center_lon": float(farm.center_lon),
                "min_lat": float(farm.min_lat),
                "max_lat": float(farm.max_lat),
                "min_lon": float(farm.min_lon),
                "max_lon": float(farm.max_lon),
                "avg_wind_speed": float(farm.avg_wind_speed),
                "nearest_substation": str(farm.nearest_substation),
                "distance_to_substation": float(farm.avg_distance),
                "total_score": float(farm.total_score),
                "turbine_model": model,
                "turbine_cost_per_unit": cost_unit,
                "capacity_mw": cap_mw,
                "annual_energy_gwh": aep_gwh,
                "wake_loss": float(result.wake_loss),
                "capacity_factor": float(result.capacity_factor),
                "lcoe": float(result.lcoe),
                "total_investment": total_inv,
            }
        )

        tid = int(farm.id)
        turbines[tid] = []
        for t in result.turbine_positions:
            turbines[tid].append(
                {
                    "id": int(t.id),
                    "latitude": float(t.latitude),
                    "longitude": float(t.longitude),
                    "effective_wind_speed": float(t.effective_wind_speed),
                    "power_output": float(t.power_output),
                    "turbine_model": model,
                }
            )

    return {"farms": farms, "turbines": turbines}


def write_generated_data_js(web_src: Path, payload: Dict[str, Any]) -> Path:
    """写入 generatedData.js（ES module）。"""
    out = web_src / "generatedData.js"
    body = (
        "// 本文件由 Python 优化流程自动生成，请勿手改（运行 main.py 或 web_viz_export 会覆盖）\n"
        f"export const farms = {json.dumps(payload['farms'], ensure_ascii=False, indent=2)};\n\n"
        f"export const turbines = {json.dumps(payload['turbines'], ensure_ascii=False, indent=2)};\n"
    )
    out.write_text(body, encoding="utf-8")
    return out


def export_for_react_app(
    run_dir: Path | str,
    layout_results: List[Dict[str, Any]],
    write_json: bool = True,
) -> Dict[str, str]:
    """
    导出 React 可视化所需数据。

    Returns:
        写入文件路径字典，如 { 'generated_js': ..., 'json': ... }
    """
    run_dir = Path(run_dir)
    project_root = run_dir.parent.parent
    payload = build_payload(layout_results)

    paths: Dict[str, str] = {}
    if write_json:
        jp = run_dir / "web_viz_export.json"
        jp.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        paths["json"] = str(jp)

    try:
        web_root = _ensure_web_viz_dir(project_root)
        web_src = web_root / "src"
        js_path = write_generated_data_js(web_src, payload)
        paths["generated_js"] = str(js_path)
        paths["web_root"] = str(web_root)
    except FileNotFoundError as e:
        paths["error"] = str(e)

    return paths


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("用法: python -m src.web_viz_export <run_dir>")
        print("示例: python -m src.web_viz_export outputs/run_20260410_210812")
        sys.exit(1)
    rd = Path(sys.argv[1])
    if not (rd / "selected_wind_farms.csv").exists():
        print("目录中缺少 selected_wind_farms.csv，无法仅由 CSV 重建（需 layout 结果）。")
        print("请先运行完整 main.py，或使用 API export_for_react_app(run_dir, layout_results)。")
        sys.exit(1)
    print("仅 CSV 时无法恢复完整 payload；请运行完整优化流程。")
    sys.exit(1)
