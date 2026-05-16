"""
风电场选址与布局优化主程序
Wind Farm Site Selection and Layout Optimization - Main Program

使用方法:
1. 准备数据: 将风速CSV文件放入data目录
2. 运行程序: python main.py
3. 查看结果: outputs目录下的结果文件

流程:
─────────────────────────────────────────────────────────────
阶段一: 数据预处理
    - 读取风速数据
    - 高度换算 (100m → 110m)
    - 计算接入站距离

阶段二: 风电场选址优化 (宏观)
    - 对所有候选点评分
    - 识别高分候选区域
    - NSGA-II/贪心算法选择3个最优风电场

阶段三: 风机布局优化 (微观) × 3
    - 为每个风电场运行GA-PSO
    - 考虑尾流效应
    - 确定8台风机的最优位置

阶段四: 结果输出
    - 生成报告
    - 导出坐标数据
─────────────────────────────────────────────────────────────
"""

import os
import sys
from pathlib import Path
from typing import Optional
import numpy as np
import pandas as pd
from datetime import datetime

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from config.params import PROJECT, SUBSTATIONS, TURBINE_5MW, TURBINE_6MW
from src.data_preprocessing import WindDataPreprocessor
from src.site_selection.optimizer import SiteSelectionOptimizer, WindFarmSite
from src.layout_optimization.optimizer import LayoutOptimizer, LayoutResult
from src.visualization import create_visualization_from_results
from src.utils.optional_area import (
    load_optional_area_polygon,
    filter_dataframe_in_polygon,
)


class WindFarmOptimizationPipeline:
    """
    风电场优化完整流程
    """
    
    def __init__(
        self,
        input_data_path: str,
        output_dir: str = "outputs",
        num_farms: int = 3,
        turbines_per_farm: int = 8,
        optional_area_geojson: Optional[str] = None,
        substations: Optional[list] = None,
    ):
        """
        初始化优化流程
        
        Args:
            input_data_path: 输入风速数据CSV路径
            output_dir: 输出目录
            num_farms: 风电场数量
            turbines_per_farm: 每个风电场风机数量
            optional_area_geojson: 可选开发区域 GeoJSON 路径；为 None 时使用项目上级目录下的 changzhi-edited.geojson（若存在）
            substations: 接入站列表（SubstationInfo 对象列表）；为 None 时使用全局 SUBSTATIONS
        """
        self.input_data_path = Path(input_data_path)
        self.output_dir = Path(PROJECT_ROOT) / output_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        self.num_farms = num_farms
        self.turbines_per_farm = turbines_per_farm
        
        # 结果存储
        self.preprocessed_data = None
        self.selected_farms = []
        self.layout_results = []
        self.optional_area_polygon = None
        
        # 接入站
        self.substations = substations if substations is not None else SUBSTATIONS
        
        if optional_area_geojson is not None:
            self._optional_area_geojson_path = Path(optional_area_geojson)
        else:
            self._optional_area_geojson_path = PROJECT_ROOT.parent / "changzhi-edited.geojson"
        
        # 创建时间戳目录
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.run_dir = self.output_dir / f"run_{timestamp}"
        self.run_dir.mkdir(parents=True, exist_ok=True)
    
    def step1_preprocess(self) -> pd.DataFrame:
        """
        步骤1: 数据预处理
        
        Returns:
            预处理后的数据
        """
        print("\n" + "=" * 70)
        print("阶段一: 数据预处理")
        print("=" * 70)
        
        preprocessor = WindDataPreprocessor(
            ref_height=100.0,
            target_height=110.0,
            shear_exponent=0.143,
            substations=self.substations,
        )
        
        # 预处理
        self.preprocessed_data = preprocessor.preprocess(
            str(self.input_data_path),
            str(self.run_dir / "preprocessed_data.csv")
        )
        
        # 打印统计
        stats = preprocessor.get_statistics(self.preprocessed_data)
        print(f"\n数据统计:")
        print(f"  总点数: {stats['total_points']}")
        print(f"  风速范围: {stats['wind_speed_110m']['min']:.2f} - "
              f"{stats['wind_speed_110m']['max']:.2f} m/s")
        print(f"  平均风速: {stats['wind_speed_110m']['mean']:.2f} m/s")
        
        return self.preprocessed_data
    
    def step2_site_selection(
        self,
        method: str = 'simple'
    ) -> list:
        """
        步骤2: 风电场选址优化
        
        Args:
            method: 优化方法 ('simple' 或 'nsga2')
        
        Returns:
            选中的风电场列表
        """
        print("\n" + "=" * 70)
        print("阶段二: 风电场选址优化")
        print("=" * 70)
        
        if self.preprocessed_data is None:
            raise ValueError("请先运行数据预处理 (step1_preprocess)")
        
        data_for_sites = self.preprocessed_data
        geo_path = self._optional_area_geojson_path
        if geo_path.exists():
            self.optional_area_polygon = load_optional_area_polygon(geo_path)
            n0 = len(data_for_sites)
            data_for_sites = filter_dataframe_in_polygon(
                data_for_sites, self.optional_area_polygon
            )
            n1 = len(data_for_sites)
            print(f"\n可选区域约束: {geo_path.name}，候选点 {n1} / {n0}（仅保留多边形内）")
            self.preprocessed_data = data_for_sites
            if n1 == 0:
                raise ValueError(
                    "可选区域内无候选点，请检查风速数据是否与 GeoJSON 范围重叠。"
                )
        else:
            print(f"\n提示: 未找到可选区域文件 {geo_path}，选址不施加多边形约束。")
            self.optional_area_polygon = None
        
        optimizer = SiteSelectionOptimizer(
            num_farms=self.num_farms,
            farm_width=4000,
            farm_height=4000,
            min_farm_spacing=10.0,
            population_size=100,
            max_generations=300,
            optional_polygon=self.optional_area_polygon,
        )
        
        optimizer.load_data(data_for_sites)
        self.selected_farms = optimizer.optimize(method=method, verbose=True)
        
        # 导出结果
        optimizer.export_results(str(self.run_dir))
        optimizer.print_summary()
        
        return self.selected_farms
    
    def step3_layout_optimization(
        self,
        population_size: int = 100,
        max_iterations: int = 300
    ) -> list:
        """
        步骤3: 风机布局优化
        
        Args:
            population_size: GA-PSO种群规模
            max_iterations: 最大迭代次数
        
        Returns:
            各风电场布局结果列表
        """
        print("\n" + "=" * 70)
        print("阶段三: 风机布局优化")
        print("=" * 70)
        
        if not self.selected_farms:
            raise ValueError("请先运行选址优化 (step2_site_selection)")
        
        self.layout_results = []
        
        for farm in self.selected_farms:
            print(f"\n{'='*60}")
            print(f"优化风电场 {farm.id}")
            print(f"{'='*60}")
            
            # 选择风机型号
            if farm.avg_wind_speed < 10:
                turbine = TURBINE_5MW
            else:
                turbine = TURBINE_6MW
            
            print(f"选用风机: {turbine.model}")
            print(f"额定功率: {turbine.rated_power} kW")
            
            # 创建布局优化器
            layout_optimizer = LayoutOptimizer(
                num_turbines=self.turbines_per_farm,
                rotor_diameter=turbine.rotor_diameter,
                min_spacing_multiplier=5,
                rated_power=turbine.rated_power,
                rated_speed=turbine.rated_speed,
                hub_height=turbine.hub_height,
                optional_area_polygon=self.optional_area_polygon,
            )
            
            # 设置参数
            layout_optimizer.set_farm_parameters(
                center_lat=farm.center_lat,
                center_lon=farm.center_lon,
                width=4000,
                height=4000,
                avg_wind_speed=farm.avg_wind_speed,
                wind_direction=270,  # 假设西风为主
                distance_to_substation=farm.avg_distance
            )
            
            # 运行优化
            result = layout_optimizer.optimize(
                population_size=population_size,
                max_iterations=max_iterations,
                verbose=True
            )
            
            # 保存结果
            layout_optimizer.print_result()
            layout_optimizer.export_result(
                str(self.run_dir / f"farm_{farm.id}_turbines.csv")
            )
            
            self.layout_results.append({
                'farm': farm,
                'result': result,
                'optimizer': layout_optimizer
            })
        
        return self.layout_results
    
    def step4_generate_report(self) -> str:
        """
        步骤4: 生成最终报告
        
        Returns:
            报告文件路径
        """
        print("\n" + "=" * 70)
        print("阶段四: 生成报告")
        print("=" * 70)
        
        report_lines = []
        report_lines.append("# 长治地区风电场选址与布局优化结果报告\n")
        report_lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        
        # 项目概述
        report_lines.append("## 一、项目概述\n")
        report_lines.append(f"- 研究区域: 长治地区")
        report_lines.append(f"- 风电场数量: {self.num_farms} 个")
        report_lines.append(f"- 单场风机数量: {self.turbines_per_farm} 台")
        report_lines.append(f"- 风机总数: {self.num_farms * self.turbines_per_farm} 台\n")
        
        # 风电场选址结果
        report_lines.append("## 二、风电场选址结果\n")
        
        for i, farm in enumerate(self.selected_farms):
            report_lines.append(f"### 风电场 {farm.id}\n")
            report_lines.append(f"| 参数 | 值 |")
            report_lines.append(f"|------|-----|")
            report_lines.append(f"| 中心坐标 | ({farm.center_lat:.5f}°N, {farm.center_lon:.5f}°E) |")
            report_lines.append(f"| 纬度范围 | {farm.min_lat:.5f}° ~ {farm.max_lat:.5f}° |")
            report_lines.append(f"| 经度范围 | {farm.min_lon:.5f}° ~ {farm.max_lon:.5f}° |")
            report_lines.append(f"| 平均风速 | {farm.avg_wind_speed:.2f} m/s |")
            report_lines.append(f"| 最近接入站 | {farm.nearest_substation} ({farm.avg_distance:.2f} km) |")
            report_lines.append(f"| 综合评分 | {farm.total_score:.2f} |")
            report_lines.append("")
        
        # 风机布局结果
        report_lines.append("## 三、风机布局结果\n")
        
        total_capacity = 0
        total_aep = 0
        
        for item in self.layout_results:
            farm = item['farm']
            result = item['result']
            
            report_lines.append(f"### 风电场 {farm.id} 风机布局\n")
            
            # 风机坐标表格
            report_lines.append("| 风机编号 | 纬度 | 经度 | 有效风速(m/s) | 功率(kW) |")
            report_lines.append("|----------|------|------|--------------|---------|")
            
            for t in result.turbine_positions:
                report_lines.append(
                    f"| {t.id} | {t.latitude:.5f} | {t.longitude:.5f} | "
                    f"{t.effective_wind_speed:.2f} | {t.power_output:.0f} |"
                )
            
            report_lines.append("")
            report_lines.append(f"**汇总:**")
            report_lines.append(f"- 装机容量: {result.total_power/1000:.1f} MW")
            report_lines.append(f"- 年发电量: {result.annual_energy/1e6:.3f} GWh")
            report_lines.append(f"- 尾流损失: {result.wake_loss*100:.2f}%")
            report_lines.append(f"- 容量系数: {result.capacity_factor:.3f}")
            report_lines.append(f"- 度电成本: {result.lcoe:.4f} 元/kWh")
            report_lines.append("")
            
            total_capacity += result.total_power
            total_aep += result.annual_energy
        
        # 总体统计
        report_lines.append("## 四、总体统计\n")
        report_lines.append(f"| 指标 | 值 |")
        report_lines.append(f"|------|-----|")
        report_lines.append(f"| 总装机容量 | {total_capacity/1000:.1f} MW |")
        report_lines.append(f"| 总年发电量 | {total_aep/1e6:.3f} GWh |")
        report_lines.append(f"| 平均容量系数 | {sum(r['result'].capacity_factor for r in self.layout_results)/len(self.layout_results):.3f} |")
        report_lines.append(f"| 平均度电成本 | {sum(r['result'].lcoe for r in self.layout_results)/len(self.layout_results):.4f} 元/kWh |")
        
        # 接入站信息
        report_lines.append("\n## 五、接入站信息\n")
        report_lines.append("| 接入站名称 | 纬度 | 经度 |")
        report_lines.append("|------------|------|------|")
        for s in self.substations:
            report_lines.append(f"| {s.name} | {s.latitude:.5f} | {s.longitude:.5f} |")
        
        # 写入文件
        report_path = self.run_dir / "optimization_report.md"
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write('\n'.join(report_lines))
        
        print(f"\n报告已生成: {report_path}")
        
        return str(report_path)
    
    def step5_generate_visualization(self) -> None:
        """
        阶段五: 生成交互式地图页面（Leaflet）及可选统计图
        
        输出 visualization.html 到本次 run 目录，用浏览器直接打开即可。
        """
        print("\n" + "=" * 70)
        print("阶段五: 生成交互式可视化页面")
        print("=" * 70)
        try:
            files = create_visualization_from_results(str(self.run_dir))
            html_map = files.get("html_map")
            if html_map:
                print(f"\n地图页面: {html_map}")
                print("请用浏览器打开上述 HTML 文件（需联网加载 OpenStreetMap 底图）。")
        except Exception as e:
            print(f"可视化生成失败，可稍后手动运行: python -m src.visualization {self.run_dir}")
            print(f"原因: {e}")
    
    def run(
        self,
        site_method: str = 'simple',
        layout_population: int = 100,
        layout_iterations: int = 300,
        skip_visualization: bool = False,
    ):
        """
        运行完整优化流程
        
        Args:
            site_method: 选址方法 ('simple' 或 'nsga2')
            layout_population: 布局优化种群规模
            layout_iterations: 布局优化迭代次数
            skip_visualization: 为 True 时跳过阶段五 HTML（供 Web API / 仅要数据时使用）
        """
        print("=" * 70)
        print("长治地区风电场选址与布局优化")
        print("=" * 70)
        print(f"\n输入数据: {self.input_data_path}")
        print(f"输出目录: {self.run_dir}")
        print(f"风电场数量: {self.num_farms}")
        print(f"每场风机数量: {self.turbines_per_farm}")
        
        # 执行各步骤
        self.step1_preprocess()
        self.step2_site_selection(method=site_method)
        self.step3_layout_optimization(
            population_size=layout_population,
            max_iterations=layout_iterations
        )
        self.step4_generate_report()
        if not skip_visualization:
            self.step5_generate_visualization()
        
        print("\n" + "=" * 70)
        print("优化完成!")
        print(f"结果目录: {self.run_dir}")
        if not skip_visualization:
            print(f"地图页面: {self.run_dir / 'visualization.html'}")
        print("=" * 70)


def main():
    """主函数"""
    # 数据文件路径 (相对于项目根目录)
    data_path = Path(__file__).parent.parent / "edited_wind-speed_100m.csv"
    
    if not data_path.exists():
        print(f"错误: 数据文件不存在: {data_path}")
        print("\n请确保风速数据文件位于正确位置")
        print("预期格式: CSV文件包含 latitude, longitude, wind_speed 列")
        return
    
    # 创建并运行优化流程
    pipeline = WindFarmOptimizationPipeline(
        input_data_path=str(data_path),
        output_dir="outputs",
        num_farms=3,
        turbines_per_farm=8
    )
    
    pipeline.run(
        site_method='simple',    # 'simple' 或 'nsga2'
        layout_population=100,
        layout_iterations=300
    )


if __name__ == "__main__":
    main()
