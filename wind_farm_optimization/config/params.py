"""
风电场选址与布局优化 - 配置参数
Wind Farm Site Selection and Layout Optimization - Configuration Parameters
"""

import os
from dataclasses import dataclass, field
from typing import List, Tuple, Dict
import numpy as np

# ============================================================================
# 1. 项目基本参数
# ============================================================================

@dataclass
class ProjectParams:
    """项目基本参数"""
    name: str = "长治地区风电场选址与布局优化"
    num_wind_farms: int = 3           # 风电场数量
    turbines_per_farm: int = 8        # 每个风电场风机数量
    total_turbines: int = 24          # 风机总数


# ============================================================================
# 2. 风机技术参数
# ============================================================================

@dataclass
class TurbineParams:
    """风机技术参数 - EN-200系列"""
    model: str = "EN-200"
    rotor_diameter: float = 200.0      # 风轮直径 D (m)
    blade_radius: float = 100.0        # 叶片半径 R (m)
    hub_height: float = 110.0          # 轮毂高度 (m)
    swept_area: float = 31416.0        # 扫风面积 (m²)
    cut_in_speed: float = 3.0          # 切入风速 (m/s)
    cut_out_speed: float = 25.0        # 切出风速 (m/s)
    generator_efficiency: float = 0.97  # 发电机效率
    design_lifetime: int = 20           # 设计寿命 (年)


@dataclass
class TurbineEN200_5MW(TurbineParams):
    """EN-200/5.0 风机参数"""
    model: str = "EN-200/5.0"
    rated_power: float = 5000.0        # 额定功率 (kW)
    rated_speed: float = 10.2          # 额定风速 (m/s)


@dataclass
class TurbineEN200_6MW(TurbineParams):
    """EN-200/6.25 风机参数"""
    model: str = "EN-200/6.25"
    rated_power: float = 6250.0        # 额定功率 (kW)
    rated_speed: float = 11.0          # 额定风速 (m/s)


# ============================================================================
# 3. 风能资源参数
# ============================================================================

@dataclass
class WindResourceParams:
    """风能资源参数"""
    reference_height: float = 100.0    # 参考高度 (m) - 风速数据高度
    target_height: float = 110.0       # 目标高度 (m) - 轮毂高度
    air_density: float = 1.225         # 空气密度 (kg/m³)
    wind_shear_exponent: float = 0.143 # 风切变指数 (1/7)
    
    @property
    def height_correction_factor(self) -> float:
        """高度换算系数: (h_target/h_ref)^α"""
        return (self.target_height / self.reference_height) ** self.wind_shear_exponent
    
    # Weibull分布默认参数
    weibull_shape: float = 2.0         # 形状因子 k
    weibull_scale: float = 7.0         # 尺度因子 A (m/s)


# ============================================================================
# 4. 电网接入站位置
# ============================================================================

@dataclass
class SubstationInfo:
    """变电站/接入站信息"""
    name: str
    latitude: float
    longitude: float


# 长治地区7个接入站
SUBSTATIONS: List[SubstationInfo] = [
    SubstationInfo("兴盛", 36.58406, 112.20197),
    SubstationInfo("沁州", 36.75887, 112.70548),
    SubstationInfo("侯堡", 36.43694, 112.97835),
    SubstationInfo("东鸣", 36.26130, 112.89804),
    SubstationInfo("长治西", 36.25609, 113.07151),
    SubstationInfo("潞城", 36.44854, 113.20881),
    SubstationInfo("大堡头", 36.05872, 112.93697),
]


# 沁水县3个模拟接入站（坐标基于沁水县风速数据范围：纬度35.39~36.06，经度111.94~112.78）
QINGSHUI_SUBSTATIONS: List[SubstationInfo] = [
    SubstationInfo("沁水北变电站", 35.95000, 112.35000),
    SubstationInfo("沁水中变电站", 35.72000, 112.40000),
    SubstationInfo("沁河南变电站", 35.53000, 112.38000),
]


# ============================================================================
# 5. 约束条件参数
# ============================================================================

@dataclass
class SiteSelectionConstraints:
    """风电场选址约束条件"""
    min_wind_speed: float = 3.0        # 最小风速 (m/s) - 切入风速
    max_wind_speed: float = 25.0       # 最大风速 (m/s) - 切出风速
    min_useful_wind_speed: float = 5.0 # 最小有用风速 (m/s)
    
    # 风电场面积参数
    farm_width: float = 4000.0         # 风电场宽度 (m)
    farm_height: float = 4000.0        # 风电场高度 (m)
    farm_area: float = 16.0            # 风电场面积 (km²)


@dataclass
class LayoutConstraints:
    """风机布局约束条件"""
    rotor_diameter: float = 200.0      # 风轮直径 D (m)
    
    # 间距约束 (倍数 × D)
    min_spacing_multiplier: float = 5.0   # 最小间距倍数
    downwind_spacing_min: float = 5.0     # 顺风向最小间距倍数
    downwind_spacing_max: float = 9.0     # 顺风向最大间距倍数
    crosswind_spacing_min: float = 3.0    # 垂直风向最小间距倍数
    crosswind_spacing_max: float = 5.0    # 垂直风向最大间距倍数
    
    @property
    def min_spacing(self) -> float:
        """最小间距 (m)"""
        return self.min_spacing_multiplier * self.rotor_diameter
    
    @property
    def downwind_spacing_range(self) -> Tuple[float, float]:
        """顺风向间距范围 (m)"""
        return (self.downwind_spacing_min * self.rotor_diameter,
                self.downwind_spacing_max * self.rotor_diameter)
    
    @property
    def crosswind_spacing_range(self) -> Tuple[float, float]:
        """垂直风向间距范围 (m)"""
        return (self.crosswind_spacing_min * self.rotor_diameter,
                self.crosswind_spacing_max * self.rotor_diameter)


# ============================================================================
# 6. 尾流模型参数
# ============================================================================

@dataclass
class WakeModelParams:
    """Jensen尾流模型参数"""
    wake_decay_coefficient: float = 0.075  # 尾流衰减系数 k (陆地)
    thrust_coefficient: float = 0.85       # 推力系数 C_T
    blade_radius: float = 100.0            # 叶片半径 R (m)
    
    # 海上风电可选参数
    offshore_decay_coefficient: float = 0.04  # 海上尾流衰减系数


# ============================================================================
# 7. 评分系统参数
# ============================================================================

@dataclass
class ScoringParams:
    """选址评分参数"""
    # 权重
    wind_speed_weight: float = 0.6         # 风速权重
    substation_distance_weight: float = 0.4  # 接入站距离权重
    
    # 风速评分标准 (m/s -> 分数)
    wind_speed_scores: Dict[str, Tuple[float, float, int]] = field(default_factory=lambda: {
        "excellent": (8.0, float('inf'), 8),   # ≥8.0 m/s -> 8分
        "good": (7.0, 8.0, 7),                  # 7.0-8.0 m/s -> 7分
        "fair_high": (6.4, 7.0, 6),            # 6.4-7.0 m/s -> 6分
        "fair_low": (5.6, 6.4, 5),             # 5.6-6.4 m/s -> 5分
        "marginal": (0, 5.6, 4),               # <5.6 m/s -> 4分
    })
    
    # 接入站距离评分标准 (km -> 分数)
    distance_scores: Dict[str, Tuple[float, float, int]] = field(default_factory=lambda: {
        "optimal": (0, 5, 8),           # 0-5 km -> 8分
        "excellent": (5, 10, 7),        # 5-10 km -> 7分
        "good": (10, 20, 6),            # 10-20 km -> 6分
        "fair": (20, 30, 5),            # 20-30 km -> 5分
        "marginal": (30, 50, 4),        # 30-50 km -> 4分
        "poor": (50, float('inf'), 3),  # >50 km -> 3分
    })


# ============================================================================
# 8. 优化算法参数
# ============================================================================

@dataclass
class NSGA2Params:
    """改进NSGA-II算法参数 (选址优化)"""
    population_size: int = 100         # 种群规模
    max_generations: int = 500         # 最大迭代次数
    crossover_rate: float = 0.8        # 交叉率
    mutation_rate: float = 0.05        # 平均变异率
    mutation_rate_min: float = 0.01    # 最小变异率
    mutation_rate_max: float = 0.15    # 最大变异率
    
    # 终止条件
    convergence_threshold: float = 1e-4  # 收敛阈值
    convergence_generations: int = 10    # 连续多少代差值小于阈值则终止


@dataclass
class GAPSOParams:
    """改进GA-PSO算法参数 (布局优化)"""
    population_size: int = 100         # 种群数量
    max_iterations: int = 500          # 最大迭代步数
    crossover_rate: float = 0.85       # 交叉率
    mutation_rate_min: float = 0.05    # 最小变异率
    mutation_rate_max: float = 0.15    # 最大变异率
    
    # PSO参数
    inertia_weight_min: float = 0.45   # 最小惯性权重
    inertia_weight_max: float = 0.80   # 最大惯性权重
    cognitive_coefficient: float = 2.0  # 认知系数 c1
    social_coefficient: float = 2.0     # 社会系数 c2
    
    # 位置限制范围
    position_limit_multiplier: float = 5.0  # ±5R


# ============================================================================
# 9. 经济参数
# ============================================================================

@dataclass
class EconomicParams:
    """经济参数"""
    turbine_cost_per_unit: float = 13000000.0  # 风机单台建设成本 (元/台)
    transmission_cost_per_km_kw: float = 30.0  # 传输成本 (元/km·kW)
    operation_cost_rate: float = 0.02      # 年运维成本率 (占投资的比例)
    equivalent_full_load_hours: float = 2800.0  # 等效满发小时数 (h)
    discount_rate: float = 0.08            # 折现率
    project_lifetime: int = 20             # 项目寿命 (年)


# ============================================================================
# 10. 全局配置实例
# ============================================================================

# 项目参数
PROJECT = ProjectParams()

# 风机参数
TURBINE_5MW = TurbineEN200_5MW()
TURBINE_6MW = TurbineEN200_6MW()

# 风能资源
WIND_RESOURCE = WindResourceParams()

# 约束条件
SITE_CONSTRAINTS = SiteSelectionConstraints()
LAYOUT_CONSTRAINTS = LayoutConstraints()

# 尾流模型
WAKE_MODEL = WakeModelParams()

# 评分系统
SCORING = ScoringParams()

# 优化算法
NSGA2 = NSGA2Params()
GAPSO = GAPSOParams()

# 经济参数
ECONOMIC = EconomicParams()


def get_turbine_by_wind_speed(wind_speed: float) -> TurbineParams:
    """根据风速选择合适的风机型号
    
    Args:
        wind_speed: 年平均风速 (m/s)
    
    Returns:
        适合的风机参数对象
    """
    if wind_speed < 10.0:
        return TURBINE_5MW
    else:
        return TURBINE_6MW


# ============================================================================
# 11. 沁水县项目参数
# ============================================================================

QINGSHUI_PROJECT = ProjectParams(
    name="沁水县风电场选址与布局优化",
    num_wind_farms=3,
    turbines_per_farm=8,
    total_turbines=24,
)


if __name__ == "__main__":
    # 打印配置信息
    print(f"项目名称: {PROJECT.name}")
    print(f"风电场数量: {PROJECT.num_wind_farms}")
    print(f"每场风机数: {PROJECT.turbines_per_farm}")
    print(f"\n风机最小间距: {LAYOUT_CONSTRAINTS.min_spacing}m")
    print(f"高度换算系数: {WIND_RESOURCE.height_correction_factor:.4f}")
    print(f"\n接入站数量: {len(SUBSTATIONS)}")
    for s in SUBSTATIONS:
        print(f"  - {s.name}: ({s.latitude}, {s.longitude})")
    print(f"\n沁水县接入站数量: {len(QINGSHUI_SUBSTATIONS)}")
    for s in QINGSHUI_SUBSTATIONS:
        print(f"  - {s.name}: ({s.latitude}, {s.longitude})")
