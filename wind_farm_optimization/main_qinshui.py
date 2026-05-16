"""
沁水县风电场选址与布局优化主程序

与长治市版本（main.py）逻辑完全一致，区别：
1. 使用沁水县风速数据 (qinshui-wind-speed_100m.csv)
2. 使用沁水县 3 个模拟接入站
3. 使用沁水县 GeoJSON (qinshui.geojson) 作为区域和可选区域
4. 报告标题和区域名改为沁水县
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.params import QINGSHUI_SUBSTATIONS, TURBINE_5MW, TURBINE_6MW
from main import WindFarmOptimizationPipeline


def main():
    """主函数"""
    data_path = PROJECT_ROOT.parent / "qinshui-wind-speed_100m.csv"

    if not data_path.exists():
        print(f"错误: 数据文件不存在: {data_path}")
        print("\n请确保沁水县风速数据文件位于正确位置")
        print("预期格式: CSV文件包含 longitude, latitude, value 列")
        return

    pipeline = WindFarmOptimizationPipeline(
        input_data_path=str(data_path),
        output_dir="outputs_qinshui",
        num_farms=3,
        turbines_per_farm=8,
        optional_area_geojson=str(PROJECT_ROOT.parent / "qinshui.geojson"),
        substations=QINGSHUI_SUBSTATIONS,
    )

    pipeline.run(
        site_method='simple',
        layout_population=100,
        layout_iterations=300
    )


if __name__ == "__main__":
    main()
