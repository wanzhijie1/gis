"""
发电功率计算模型
Power Calculation Model

用于计算风机发电功率、年发电量和经济指标
"""

import numpy as np
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass
from scipy import special

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import (
    TURBINE_5MW, TURBINE_6MW, ECONOMIC, WIND_RESOURCE
)
from src.utils.wind_utils import (
    turbine_power_output, turbine_power_curve_vectorized,
    annual_energy_production, capacity_factor
)


@dataclass
class PowerResult:
    """发电计算结果"""
    instantaneous_power: float    # 瞬时功率 (kW)
    annual_energy: float          # 年发电量 (kWh)
    capacity_factor: float        # 容量系数
    equivalent_hours: float       # 等效满发小时数


@dataclass
class EconomicResult:
    """经济指标结果"""
    total_investment: float       # 总投资 (元)
    annual_revenue: float         # 年收入 (元)
    annual_cost: float            # 年运维成本 (元)
    lcoe: float                   # 度电成本 (元/kWh)
    payback_period: float         # 投资回收期 (年)
    npv: float                    # 净现值 (元)


class PowerCalculator:
    """
    发电功率计算器
    
    功能:
    1. 计算单台风机功率
    2. 计算风电场总功率 (考虑尾流)
    3. 计算年发电量
    4. 计算经济指标 (LCOE, NPV等)
    """
    
    def __init__(
        self,
        rated_power: float = 5000.0,
        rated_speed: float = 10.2,
        cut_in_speed: float = 3.0,
        cut_out_speed: float = 25.0,
        efficiency: float = 0.97,
        weibull_k: float = 2.0
    ):
        """
        初始化功率计算器
        
        Args:
            rated_power: 额定功率 (kW)
            rated_speed: 额定风速 (m/s)
            cut_in_speed: 切入风速 (m/s)
            cut_out_speed: 切出风速 (m/s)
            efficiency: 发电机效率
            weibull_k: Weibull形状因子
        """
        self.rated_power = rated_power
        self.rated_speed = rated_speed
        self.cut_in_speed = cut_in_speed
        self.cut_out_speed = cut_out_speed
        self.efficiency = efficiency
        self.weibull_k = weibull_k
    
    def power_output(self, wind_speed: float) -> float:
        """
        计算单台风机瞬时功率
        
        功率曲线模型:
        ─────────────────────────────────────────────────────────
                ⎧ 0,                           v < v_cut-in
                ⎪
                ⎪                  ⎛  v  ⎞³
        P(v) = ⎨ P_rated × η × ⎜─────⎟ ,   v_cut-in ≤ v < v_rated
                ⎪                  ⎝v_rated⎠
                ⎪
                ⎪ P_rated × η,                 v_rated ≤ v ≤ v_cut-out
                ⎪
                ⎩ 0,                           v > v_cut-out
        ─────────────────────────────────────────────────────────
        
        Args:
            wind_speed: 风速 (m/s)
        
        Returns:
            瞬时功率 (kW)
        """
        return turbine_power_output(
            wind_speed, self.rated_power, self.rated_speed,
            self.cut_in_speed, self.cut_out_speed, self.efficiency
        )
    
    def farm_power_output(
        self, 
        effective_velocities: List[float]
    ) -> Tuple[float, List[float]]:
        """
        计算风电场总功率
        
        Args:
            effective_velocities: 各风机有效风速列表 (m/s)
        
        Returns:
            (总功率kW, 各风机功率列表)
        """
        individual_powers = [
            self.power_output(v) for v in effective_velocities
        ]
        total_power = sum(individual_powers)
        
        return total_power, individual_powers
    
    def annual_energy(
        self, 
        avg_wind_speed: float,
        availability: float = 0.97
    ) -> float:
        """
        计算单台风机年发电量
        
        基于Weibull分布的年发电量计算:
        ─────────────────────────────────────────────────────────
                        ∞
        AEP = T × η_a × ∫ P(v) × f(v) dv
                        0
        
        Weibull概率密度函数:
               k   ⎛ v ⎞^(k-1)     ⎛ v ⎞^k
        f(v) = ─ × ⎜───⎟     × exp⎜-⎜───⎟  ⎟
               A   ⎝ A ⎠          ⎝ ⎝ A ⎠  ⎠
        
        尺度因子: A = v_mean / Γ(1 + 1/k)
        ─────────────────────────────────────────────────────────
        
        Args:
            avg_wind_speed: 年平均风速 (m/s)
            availability: 风机可用率
        
        Returns:
            年发电量 (kWh)
        """
        return annual_energy_production(
            avg_wind_speed, self.rated_power, self.rated_speed,
            self.cut_in_speed, self.cut_out_speed, self.efficiency,
            self.weibull_k, availability
        )
    
    def farm_annual_energy(
        self,
        avg_wind_speeds: List[float],
        wake_factors: Optional[List[float]] = None,
        availability: float = 0.97
    ) -> Tuple[float, List[float]]:
        """
        计算风电场年发电量
        
        Args:
            avg_wind_speeds: 各风机位置年平均风速 (m/s)
            wake_factors: 尾流衰减因子 (0-1), None表示不考虑尾流
            availability: 风机可用率
        
        Returns:
            (总年发电量kWh, 各风机年发电量列表)
        """
        individual_aep = []
        
        for i, v in enumerate(avg_wind_speeds):
            # 考虑尾流影响
            if wake_factors is not None:
                v = v * wake_factors[i]
            
            aep = self.annual_energy(v, availability)
            individual_aep.append(aep)
        
        total_aep = sum(individual_aep)
        
        return total_aep, individual_aep
    
    def calculate_capacity_factor(
        self, 
        annual_energy_kwh: float,
        num_turbines: int = 1
    ) -> float:
        """
        计算容量系数
        
        公式:
        ─────────────────────────────────────────────────────────
                      AEP
        CF = ─────────────────────
             N × P_rated × 8760
        ─────────────────────────────────────────────────────────
        
        Args:
            annual_energy_kwh: 年发电量 (kWh)
            num_turbines: 风机数量
        
        Returns:
            容量系数 (0-1)
        """
        max_energy = num_turbines * self.rated_power * 8760
        return annual_energy_kwh / max_energy
    
    def calculate_equivalent_hours(
        self, 
        annual_energy_kwh: float,
        num_turbines: int = 1
    ) -> float:
        """
        计算等效满发小时数
        
        公式:
        ─────────────────────────────────────────────────────────
                     AEP
        EFLH = ───────────────
               N × P_rated
        ─────────────────────────────────────────────────────────
        
        Args:
            annual_energy_kwh: 年发电量 (kWh)
            num_turbines: 风机数量
        
        Returns:
            等效满发小时数 (h)
        """
        return annual_energy_kwh / (num_turbines * self.rated_power)


class EconomicCalculator:
    """
    经济指标计算器
    
    计算风电场的经济可行性指标:
    - 度电成本 (LCOE)
    - 净现值 (NPV)
    - 投资回收期
    """
    
    def __init__(
        self,
        turbine_cost_per_unit: float = ECONOMIC.turbine_cost_per_unit,
        transmission_cost_per_km_kw: float = ECONOMIC.transmission_cost_per_km_kw,
        operation_cost_rate: float = 0.02,
        electricity_price: float = 0.5,
        discount_rate: float = 0.08,
        project_lifetime: int = 20
    ):
        """
        初始化经济计算器
        
        Args:
            turbine_cost_per_unit: 风机单台建设成本 (元/台)
            transmission_cost_per_km_kw: 传输成本 (元/km·kW)
            operation_cost_rate: 年运维成本率
            electricity_price: 电价 (元/kWh)
            discount_rate: 折现率
            project_lifetime: 项目寿命 (年)
        """
        self.turbine_cost_per_unit = turbine_cost_per_unit
        self.transmission_cost_per_km_kw = transmission_cost_per_km_kw
        self.operation_cost_rate = operation_cost_rate
        self.electricity_price = electricity_price
        self.discount_rate = discount_rate
        self.project_lifetime = project_lifetime
    
    def calculate_investment(
        self,
        num_turbines: int,
        total_capacity_kw: float,
        transmission_distance_km: float
    ) -> float:
        """
        计算总投资
        
        公式:
        ─────────────────────────────────────────────────────────
        I = C_unit × N + C_trans × D × P
        
        其中:
        - C_unit: 风机单台建设成本 (元/台)
        - N: 风机数量
        - C_trans: 传输单位成本 (元/km·kW)
        - P: 总装机容量 (kW)
        - D: 传输距离 (km)
        ─────────────────────────────────────────────────────────
        
        Args:
            num_turbines: 风机数量
            total_capacity_kw: 总装机容量 (kW)
            transmission_distance_km: 传输距离 (km)
        
        Returns:
            总投资 (元)
        """
        turbine_cost = self.turbine_cost_per_unit * num_turbines
        transmission_cost = (
            self.transmission_cost_per_km_kw * 
            transmission_distance_km * total_capacity_kw
        )
        
        return turbine_cost + transmission_cost
    
    def calculate_lcoe(
        self,
        total_investment: float,
        annual_energy_kwh: float,
        annual_operation_cost: Optional[float] = None
    ) -> float:
        """
        计算度电成本 (LCOE)
        
        简化公式:
        ─────────────────────────────────────────────────────────
               I × CRF + O&M
        LCOE = ─────────────────
                   AEP
        
        资本回收系数 CRF = r(1+r)^n / ((1+r)^n - 1)
        ─────────────────────────────────────────────────────────
        
        Args:
            total_investment: 总投资 (元)
            annual_energy_kwh: 年发电量 (kWh)
            annual_operation_cost: 年运维成本 (元), None则按比例计算
        
        Returns:
            度电成本 (元/kWh)
        """
        # 资本回收系数
        r = self.discount_rate
        n = self.project_lifetime
        crf = (r * (1 + r) ** n) / ((1 + r) ** n - 1)
        
        # 年运维成本
        if annual_operation_cost is None:
            annual_operation_cost = total_investment * self.operation_cost_rate
        
        # 年化成本
        annual_cost = total_investment * crf + annual_operation_cost
        
        # 度电成本
        lcoe = annual_cost / annual_energy_kwh if annual_energy_kwh > 0 else float('inf')
        
        return lcoe
    
    def calculate_npv(
        self,
        total_investment: float,
        annual_energy_kwh: float
    ) -> float:
        """
        计算净现值 (NPV)
        
        公式:
        ─────────────────────────────────────────────────────────
               n   Revenue_t - Cost_t
        NPV = Σ  ─────────────────────  - I
              t=1      (1 + r)^t
        ─────────────────────────────────────────────────────────
        
        Args:
            total_investment: 总投资 (元)
            annual_energy_kwh: 年发电量 (kWh)
        
        Returns:
            净现值 (元)
        """
        annual_revenue = annual_energy_kwh * self.electricity_price
        annual_cost = total_investment * self.operation_cost_rate
        annual_net_income = annual_revenue - annual_cost
        
        # 计算各年现值之和
        npv = -total_investment
        for t in range(1, self.project_lifetime + 1):
            pv = annual_net_income / ((1 + self.discount_rate) ** t)
            npv += pv
        
        return npv
    
    def calculate_payback_period(
        self,
        total_investment: float,
        annual_energy_kwh: float
    ) -> float:
        """
        计算投资回收期
        
        简单回收期:
        ─────────────────────────────────────────────────────────
                      I
        Payback = ─────────────────
                  Revenue - O&M
        ─────────────────────────────────────────────────────────
        
        Args:
            total_investment: 总投资 (元)
            annual_energy_kwh: 年发电量 (kWh)
        
        Returns:
            投资回收期 (年)
        """
        annual_revenue = annual_energy_kwh * self.electricity_price
        annual_cost = total_investment * self.operation_cost_rate
        annual_net_income = annual_revenue - annual_cost
        
        if annual_net_income <= 0:
            return float('inf')
        
        return total_investment / annual_net_income
    
    def calculate_all(
        self,
        num_turbines: int,
        total_capacity_kw: float,
        transmission_distance_km: float,
        annual_energy_kwh: float
    ) -> EconomicResult:
        """
        计算所有经济指标
        
        Args:
            num_turbines: 风机数量
            total_capacity_kw: 总装机容量 (kW)
            transmission_distance_km: 传输距离 (km)
            annual_energy_kwh: 年发电量 (kWh)
        
        Returns:
            EconomicResult对象
        """
        investment = self.calculate_investment(
            num_turbines, total_capacity_kw, transmission_distance_km
        )
        annual_revenue = annual_energy_kwh * self.electricity_price
        annual_cost = investment * self.operation_cost_rate
        lcoe = self.calculate_lcoe(investment, annual_energy_kwh)
        payback = self.calculate_payback_period(investment, annual_energy_kwh)
        npv = self.calculate_npv(investment, annual_energy_kwh)
        
        return EconomicResult(
            total_investment=investment,
            annual_revenue=annual_revenue,
            annual_cost=annual_cost,
            lcoe=lcoe,
            payback_period=payback,
            npv=npv
        )


if __name__ == "__main__":
    # 测试功率计算
    print("发电功率计算测试")
    print("=" * 60)
    
    calc = PowerCalculator(
        rated_power=5000,
        rated_speed=10.2,
        weibull_k=2.0
    )
    
    # 测试不同风速下的功率
    wind_speeds = [3, 5, 7, 8, 10, 10.2, 12, 15, 25, 26]
    
    print("风速(m/s)  功率(kW)  占额定功率(%)")
    print("-" * 40)
    for v in wind_speeds:
        p = calc.power_output(v)
        ratio = p / calc.rated_power * 100
        print(f"  {v:5.1f}      {p:6.0f}       {ratio:5.1f}")
    
    # 测试年发电量
    print("\n年发电量计算")
    print("-" * 40)
    
    avg_speeds = [6.0, 7.0, 8.0, 9.0]
    for v in avg_speeds:
        aep = calc.annual_energy(v)
        cf = calc.calculate_capacity_factor(aep, 1)
        hours = calc.calculate_equivalent_hours(aep, 1)
        print(f"平均风速 {v} m/s:")
        print(f"  年发电量: {aep/1e6:.2f} GWh")
        print(f"  容量系数: {cf:.3f}")
        print(f"  等效满发小时数: {hours:.0f} h")
    
    # 测试经济计算
    print("\n经济指标计算")
    print("=" * 60)
    
    econ = EconomicCalculator()
    
    # 8台5MW风机的风电场
    capacity = 8 * 5000  # 40 MW
    distance = 15  # km
    aep = 8 * calc.annual_energy(7.5)  # 假设平均风速7.5m/s
    
    result = econ.calculate_all(8, capacity, distance, aep)
    
    print(f"风电场规模: {capacity/1000:.0f} MW")
    print(f"传输距离: {distance} km")
    print(f"年发电量: {aep/1e6:.2f} GWh")
    print()
    print(f"总投资: {result.total_investment/1e8:.2f} 亿元")
    print(f"年收入: {result.annual_revenue/1e6:.2f} 万元")
    print(f"年运维成本: {result.annual_cost/1e6:.2f} 万元")
    print(f"度电成本 (LCOE): {result.lcoe:.3f} 元/kWh")
    print(f"投资回收期: {result.payback_period:.1f} 年")
    print(f"净现值 (NPV): {result.npv/1e8:.2f} 亿元")
