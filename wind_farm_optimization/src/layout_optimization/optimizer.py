"""
风机布局优化主程序
Turbine Layout Optimizer

整合尾流模型、发电功率计算和GA-PSO算法
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Dict, Optional, Any
from dataclasses import dataclass
from pathlib import Path
from shapely.geometry import Point, box
from shapely.ops import nearest_points

import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import (
    PROJECT, LAYOUT_CONSTRAINTS, TURBINE_5MW, TURBINE_6MW,
    WAKE_MODEL, ECONOMIC
)
from src.utils.geo_utils import (
    degrees_to_meters,
    meters_to_degrees,
    get_bounding_box,
)
from .wake_model import JensenWakeModel, MultiWakeModel
from .power_model import PowerCalculator, EconomicCalculator
from .ga_pso import GAPSOOptimizer


@dataclass
class TurbinePosition:
    """风机位置"""
    id: int
    x: float              # 相对x坐标 (m)
    y: float              # 相对y坐标 (m)
    latitude: float       # 纬度
    longitude: float      # 经度
    local_wind_speed: float  # 本地风速 (m/s)
    effective_wind_speed: float  # 有效风速 (考虑尾流)
    power_output: float   # 功率输出 (kW)


@dataclass
class LayoutResult:
    """布局优化结果"""
    turbine_positions: List[TurbinePosition]
    total_power: float        # 总功率 (kW)
    annual_energy: float      # 年发电量 (kWh)
    wake_loss: float          # 尾流损失比例
    lcoe: float               # 度电成本 (元/kWh)
    capacity_factor: float    # 容量系数


class LayoutOptimizer:
    """
    风机布局优化器
    
    优化目标: 最小化度电成本 (LCOE)
    
    流程:
    ─────────────────────────────────────────────────────────
    1. 设置风电场参数 (边界、风速数据)
    2. 初始化尾流模型和功率计算器
    3. 运行GA-PSO优化
    4. 计算最终布局的详细指标
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        num_turbines: int = 8,
        rotor_diameter: float = 200.0,
        min_spacing_multiplier: float = 5.0,
        rated_power: float = 5000.0,
        rated_speed: float = 10.2,
        hub_height: float = 110.0,
        optional_area_polygon: Optional[Any] = None,
    ):
        """
        初始化布局优化器
        
        Args:
            num_turbines: 风机数量
            rotor_diameter: 风轮直径 (m)
            min_spacing_multiplier: 最小间距倍数 (xD)
            rated_power: 额定功率 (kW)
            rated_speed: 额定风速 (m/s)
            hub_height: 轮毂高度 (m)
            optional_area_polygon: 可选开发区域多边形；机位需同时满足本场矩形与该多边形约束。
        """
        self.num_turbines = num_turbines
        self.rotor_diameter = rotor_diameter
        self.min_spacing = min_spacing_multiplier * rotor_diameter
        self.rated_power = rated_power
        self.rated_speed = rated_speed
        self.hub_height = hub_height
        
        # 风电场边界 (待设置)
        self.farm_bounds = None
        self.center_lat = None
        self.center_lon = None
        
        # 风速数据 (待设置)
        self.avg_wind_speed = None
        self.wind_direction = 270.0  # 默认西风
        
        # 初始化模型
        self.wake_model = JensenWakeModel(
            rotor_radius=rotor_diameter / 2,
            wake_decay_coeff=WAKE_MODEL.wake_decay_coefficient,
            thrust_coefficient=WAKE_MODEL.thrust_coefficient
        )
        self.multi_wake_model = MultiWakeModel(self.wake_model)
        
        self.power_calculator = PowerCalculator(
            rated_power=rated_power,
            rated_speed=rated_speed
        )
        
        self.economic_calculator = EconomicCalculator()
        
        # 优化器 (待初始化)
        self.ga_pso = None
        
        # 结果
        self.best_layout = None
        self.result = None
        self.optional_area_polygon = optional_area_polygon
        self.allowed_area_polygon = None
    
    def set_farm_parameters(
        self,
        center_lat: float,
        center_lon: float,
        width: float = 4000.0,
        height: float = 4000.0,
        avg_wind_speed: float = 7.0,
        wind_direction: float = 270.0,
        distance_to_substation: float = 20.0
    ):
        """
        设置风电场参数
        
        Args:
            center_lat: 中心纬度
            center_lon: 中心经度
            width: 宽度 (m)
            height: 高度 (m)
            avg_wind_speed: 平均风速 (m/s)
            wind_direction: 主导风向 (度)
            distance_to_substation: 到接入站距离 (km)
        """
        self.center_lat = center_lat
        self.center_lon = center_lon
        self.farm_bounds = (0, width, 0, height)
        self.avg_wind_speed = avg_wind_speed
        self.wind_direction = wind_direction
        self.distance_to_substation = distance_to_substation
        self._build_allowed_area_polygon(width, height)
        
        print(f"风电场参数设置:")
        print(f"  中心位置: ({center_lat:.5f}, {center_lon:.5f})")
        print(f"  尺寸: {width/1000:.1f}km × {height/1000:.1f}km")
        print(f"  平均风速: {avg_wind_speed:.1f} m/s")
        print(f"  主导风向: {wind_direction}°")

    def _build_allowed_area_polygon(self, width: float, height: float) -> None:
        """构建风电场矩形与可选区域多边形的交集，作为机位允许区域。"""
        min_lat, max_lat, min_lon, max_lon = get_bounding_box(
            self.center_lat, self.center_lon, width, height
        )
        farm_rect = box(min_lon, min_lat, max_lon, max_lat)
        if self.optional_area_polygon is None:
            self.allowed_area_polygon = farm_rect
            return

        allowed = farm_rect.intersection(self.optional_area_polygon)
        if allowed.is_empty:
            raise ValueError("当前风电场矩形与可选区域没有交集，无法进行布局优化。")
        self.allowed_area_polygon = allowed

    def _xy_to_lon_lat(self, x: float, y: float) -> Tuple[float, float]:
        """将风电场局部米制坐标转换为经纬度。"""
        w = self.farm_bounds[1]
        h = self.farm_bounds[3]
        delta_lon, delta_lat = meters_to_degrees(
            self.center_lat,
            x - w / 2,
            y - h / 2,
        )
        lon = self.center_lon + delta_lon
        lat = self.center_lat + delta_lat
        return float(lon), float(lat)

    def _lon_lat_to_xy(self, lon: float, lat: float) -> Tuple[float, float]:
        """将经纬度转换为风电场局部米制坐标。"""
        w = self.farm_bounds[1]
        h = self.farm_bounds[3]
        dx_m, dy_m = degrees_to_meters(
            self.center_lat,
            lat - self.center_lat,
            lon - self.center_lon,
        )
        x = float(dx_m + w / 2)
        y = float(dy_m + h / 2)
        return x, y

    def _is_xy_in_allowed_area(self, x: float, y: float) -> bool:
        """检查局部坐标是否位于允许区域内。"""
        if self.allowed_area_polygon is None:
            return True
        lon, lat = self._xy_to_lon_lat(x, y)
        return bool(self.allowed_area_polygon.covers(Point(lon, lat)))

    def _repair_xy_to_allowed_area(self, x: float, y: float) -> Tuple[float, float]:
        """将局部坐标修复到允许区域内。"""
        x = float(min(max(x, self.farm_bounds[0]), self.farm_bounds[1]))
        y = float(min(max(y, self.farm_bounds[2]), self.farm_bounds[3]))
        if self.allowed_area_polygon is None:
            return x, y

        lon, lat = self._xy_to_lon_lat(x, y)
        p = Point(lon, lat)
        if self.allowed_area_polygon.covers(p):
            return x, y

        nearest = nearest_points(p, self.allowed_area_polygon)[1]
        rx, ry = self._lon_lat_to_xy(float(nearest.x), float(nearest.y))
        rx = float(min(max(rx, self.farm_bounds[0]), self.farm_bounds[1]))
        ry = float(min(max(ry, self.farm_bounds[2]), self.farm_bounds[3]))
        return rx, ry
    
    def _fitness_function(self, positions: np.ndarray) -> float:
        """
        适应度函数 - 计算LCOE
        
        目标: 最小化度电成本
        
        公式:
        ─────────────────────────────────────────────────────────
                    总成本
        LCOE = ─────────────────
                 年发电量
        
        考虑因素:
        1. 尾流损失影响发电量
        2. 传输距离影响成本
        ─────────────────────────────────────────────────────────
        
        Args:
            positions: 风机位置数组 (num_turbines, 2)
        
        Returns:
            LCOE (元/kWh), 越小越好
        """
        # 转换为位置元组列表
        positions_list = [(p[0], p[1]) for p in positions]
        for x, y in positions_list:
            if not self._is_xy_in_allowed_area(float(x), float(y)):
                return float('inf')
        
        # 计算有效风速 (考虑尾流)
        effective_velocities = self.multi_wake_model.calculate_all_effective_velocities(
            self.avg_wind_speed,
            positions_list,
            self.wind_direction
        )
        
        # 计算年发电量
        total_aep = 0
        for v_eff in effective_velocities:
            aep = self.power_calculator.annual_energy(v_eff)
            total_aep += aep
        
        if total_aep <= 0:
            return float('inf')
        
        # 计算总容量
        total_capacity = self.num_turbines * self.rated_power
        
        # 计算LCOE
        economic = self.economic_calculator.calculate_all(
            self.num_turbines,
            total_capacity,
            self.distance_to_substation,
            total_aep
        )
        
        return economic.lcoe
    
    def optimize(
        self,
        population_size: int = 100,
        max_iterations: int = 300,
        verbose: bool = True
    ) -> LayoutResult:
        """
        执行布局优化
        
        Args:
            population_size: GA-PSO种群规模
            max_iterations: 最大迭代次数
            verbose: 是否打印详细信息
        
        Returns:
            LayoutResult对象
        """
        if self.farm_bounds is None:
            raise ValueError("请先设置风电场参数 (set_farm_parameters)")
        
        # 初始化GA-PSO优化器
        self.ga_pso = GAPSOOptimizer(
            num_turbines=self.num_turbines,
            farm_bounds=self.farm_bounds,
            min_spacing=self.min_spacing,
            point_validator=self._is_xy_in_allowed_area,
            point_repair=self._repair_xy_to_allowed_area,
            population_size=population_size,
            max_iterations=max_iterations
        )
        
        # 设置适应度函数
        self.ga_pso.set_fitness_function(self._fitness_function)
        
        # 运行优化
        best_positions, best_fitness, history = self.ga_pso.optimize(verbose=verbose)
        
        self.best_layout = best_positions
        
        # 计算详细结果
        self.result = self._calculate_result(best_positions)
        
        return self.result
    
    def _calculate_result(self, positions: np.ndarray) -> LayoutResult:
        """
        计算布局详细结果
        
        Args:
            positions: 最优布局位置数组
        
        Returns:
            LayoutResult对象
        """
        w = self.farm_bounds[1]
        h = self.farm_bounds[3]
        min_lat, max_lat, min_lon, max_lon = get_bounding_box(
            self.center_lat, self.center_lon, w, h
        )
        # 先裁剪到本场矩形（与选址/地图一致），尾流与功率基于裁剪后的米制坐标
        clamped_xy: List[Tuple[float, float]] = []
        clamped_latlon: List[Tuple[float, float]] = []
        for pos in positions:
            nx, ny = self._repair_xy_to_allowed_area(float(pos[0]), float(pos[1]))
            lon, lat = self._xy_to_lon_lat(nx, ny)
            lat = float(min(max(lat, min_lat), max_lat))
            lon = float(min(max(lon, min_lon), max_lon))
            nx, ny = self._lon_lat_to_xy(lon, lat)
            clamped_xy.append((nx, ny))
            clamped_latlon.append((lat, lon))

        positions_list = clamped_xy
        effective_velocities = self.multi_wake_model.calculate_all_effective_velocities(
            self.avg_wind_speed,
            positions_list,
            self.wind_direction,
        )
        wake_loss = self.multi_wake_model.calculate_wake_loss(
            self.avg_wind_speed,
            positions_list,
            self.wind_direction,
        )

        turbine_positions = []
        total_power = 0
        total_aep = 0
        for i, ((nx, ny), (lat, lon), v_eff) in enumerate(
            zip(clamped_xy, clamped_latlon, effective_velocities)
        ):
            power = self.power_calculator.power_output(v_eff)
            aep = self.power_calculator.annual_energy(v_eff)
            
            turbine = TurbinePosition(
                id=i + 1,
                x=nx,
                y=ny,
                latitude=lat,
                longitude=lon,
                local_wind_speed=self.avg_wind_speed,
                effective_wind_speed=v_eff,
                power_output=power
            )
            
            turbine_positions.append(turbine)
            total_power += power
            total_aep += aep
        
        # 计算经济指标
        total_capacity = self.num_turbines * self.rated_power
        economic = self.economic_calculator.calculate_all(
            self.num_turbines,
            total_capacity,
            self.distance_to_substation,
            total_aep
        )
        
        # 计算容量系数
        cf = self.power_calculator.calculate_capacity_factor(total_aep, self.num_turbines)
        
        return LayoutResult(
            turbine_positions=turbine_positions,
            total_power=total_power,
            annual_energy=total_aep,
            wake_loss=wake_loss,
            lcoe=economic.lcoe,
            capacity_factor=cf
        )
    
    def print_result(self):
        """打印优化结果"""
        if self.result is None:
            print("尚未完成布局优化")
            return
        
        print("\n" + "=" * 70)
        print("风机布局优化结果")
        print("=" * 70)
        
        print("\n风机位置:")
        print("-" * 70)
        print(f"{'编号':<6}{'x(m)':<10}{'y(m)':<10}{'纬度':<12}{'经度':<12}{'有效风速':<10}{'功率(kW)':<10}")
        print("-" * 70)
        
        for t in self.result.turbine_positions:
            print(f"{t.id:<6}{t.x:<10.0f}{t.y:<10.0f}"
                  f"{t.latitude:<12.5f}{t.longitude:<12.5f}"
                  f"{t.effective_wind_speed:<10.2f}{t.power_output:<10.0f}")
        
        print("-" * 70)
        
        print(f"\n汇总信息:")
        print(f"  风机数量: {self.num_turbines} 台")
        print(f"  总功率: {self.result.total_power/1000:.1f} MW")
        print(f"  年发电量: {self.result.annual_energy/1e6:.3f} GWh")
        print(f"  尾流损失: {self.result.wake_loss*100:.2f}%")
        print(f"  容量系数: {self.result.capacity_factor:.3f}")
        print(f"  度电成本: {self.result.lcoe:.4f} 元/kWh")
        
        print("=" * 70)
    
    def export_result(self, output_path: str):
        """
        导出结果到CSV
        
        Args:
            output_path: 输出文件路径
        """
        if self.result is None:
            print("尚未完成布局优化")
            return
        
        data = []
        for t in self.result.turbine_positions:
            data.append({
                'turbine_id': t.id,
                'x_m': t.x,
                'y_m': t.y,
                'latitude': t.latitude,
                'longitude': t.longitude,
                'local_wind_speed': t.local_wind_speed,
                'effective_wind_speed': t.effective_wind_speed,
                'power_output_kw': t.power_output
            })
        
        df = pd.DataFrame(data)
        df.to_csv(output_path, index=False)
        print(f"结果已保存至: {output_path}")
    
    def visualize(self, save_path: Optional[str] = None):
        """
        可视化布局结果
        
        Args:
            save_path: 保存路径 (可选)
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as patches
        except ImportError:
            print("需要安装matplotlib: pip install matplotlib")
            return
        
        if self.result is None:
            print("尚未完成布局优化")
            return
        
        fig, ax = plt.subplots(figsize=(10, 10))
        
        # 绘制风电场边界
        farm_rect = patches.Rectangle(
            (0, 0),
            self.farm_bounds[1],
            self.farm_bounds[3],
            linewidth=2,
            edgecolor='black',
            facecolor='lightgreen',
            alpha=0.3
        )
        ax.add_patch(farm_rect)
        
        # 绘制风机
        for t in self.result.turbine_positions:
            # 风机位置
            circle = plt.Circle(
                (t.x, t.y),
                self.rotor_diameter / 2,
                color='blue',
                alpha=0.5
            )
            ax.add_patch(circle)
            
            # 标签
            ax.annotate(
                f'{t.id}',
                (t.x, t.y),
                ha='center',
                va='center',
                fontsize=10,
                fontweight='bold'
            )
        
        # 绘制风向
        wind_rad = np.radians(self.wind_direction + 180)
        arrow_start = (self.farm_bounds[1] * 0.9, self.farm_bounds[3] * 0.9)
        arrow_dx = 300 * np.cos(wind_rad)
        arrow_dy = 300 * np.sin(wind_rad)
        ax.arrow(
            arrow_start[0], arrow_start[1],
            arrow_dx, arrow_dy,
            head_width=100,
            head_length=50,
            fc='red',
            ec='red'
        )
        ax.text(
            arrow_start[0], arrow_start[1] + 200,
            f'Wind: {self.wind_direction}°',
            ha='center'
        )
        
        ax.set_xlim(-200, self.farm_bounds[1] + 200)
        ax.set_ylim(-200, self.farm_bounds[3] + 200)
        ax.set_aspect('equal')
        ax.set_xlabel('X (m)')
        ax.set_ylabel('Y (m)')
        ax.set_title(f'Wind Farm Layout ({self.num_turbines} Turbines)\n'
                    f'Wake Loss: {self.result.wake_loss*100:.1f}%, '
                    f'LCOE: {self.result.lcoe:.4f} ¥/kWh')
        ax.grid(True, alpha=0.3)
        
        if save_path:
            plt.savefig(save_path, dpi=150, bbox_inches='tight')
            print(f"图片已保存至: {save_path}")
        
        plt.show()


if __name__ == "__main__":
    # 测试布局优化
    print("风机布局优化测试")
    
    optimizer = LayoutOptimizer(
        num_turbines=8,
        rotor_diameter=200,
        min_spacing_multiplier=5,
        rated_power=5000,
        rated_speed=10.2
    )
    
    # 设置风电场参数
    optimizer.set_farm_parameters(
        center_lat=36.5,
        center_lon=112.5,
        width=4000,
        height=4000,
        avg_wind_speed=7.5,
        wind_direction=270,
        distance_to_substation=15
    )
    
    # 运行优化
    result = optimizer.optimize(
        population_size=50,
        max_iterations=100,
        verbose=True
    )
    
    # 打印结果
    optimizer.print_result()
