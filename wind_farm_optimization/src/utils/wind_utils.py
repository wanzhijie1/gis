"""
风能计算工具函数
Wind Energy Calculation Utilities
"""

import numpy as np
from typing import Tuple, Optional
from scipy import special

# NumPy 2.0 移除 np.trapz，等价接口为 np.trapezoid
_np_trapz = np.trapezoid if hasattr(np, "trapezoid") else np.trapz


def wind_speed_height_correction(
    wind_speed: float,
    ref_height: float,
    target_height: float,
    shear_exponent: float = 0.143
) -> float:
    """
    风速高度换算 (幂律公式)
    
    Power Law Formula:
    ─────────────────────────────────────────────────────────
                    ⎛ h_target ⎞^α
    v_target = v_ref × ⎜─────────⎟
                    ⎝  h_ref  ⎠
    
    其中:
    - v_target: 目标高度风速 (m/s)
    - v_ref: 参考高度风速 (m/s)
    - h_target: 目标高度 (m)
    - h_ref: 参考高度 (m)
    - α: 风切变指数 (无量纲), 典型值 0.143 (1/7)
    ─────────────────────────────────────────────────────────
    
    Args:
        wind_speed: 参考高度风速 (m/s)
        ref_height: 参考高度 (m)
        target_height: 目标高度 (m)
        shear_exponent: 风切变指数, 默认0.143
    
    Returns:
        目标高度风速 (m/s)
    """
    return wind_speed * (target_height / ref_height) ** shear_exponent


def wind_power_density(
    wind_speed: float,
    air_density: float = 1.225
) -> float:
    """
    计算风功率密度
    
    Wind Power Density Formula:
    ─────────────────────────────────────────────────────────
           1
    WPD = ─── × ρ × v³  (W/m²)
           2
    
    其中:
    - WPD: 风功率密度 (W/m²)
    - ρ: 空气密度 (kg/m³), 标准大气压下约1.225
    - v: 风速 (m/s)
    ─────────────────────────────────────────────────────────
    
    Args:
        wind_speed: 风速 (m/s)
        air_density: 空气密度 (kg/m³)
    
    Returns:
        风功率密度 (W/m²)
    """
    return 0.5 * air_density * wind_speed ** 3


def turbine_power_output(
    wind_speed: float,
    rated_power: float,
    rated_speed: float,
    cut_in_speed: float = 3.0,
    cut_out_speed: float = 25.0,
    efficiency: float = 0.97
) -> float:
    """
    计算风机输出功率
    
    Power Curve Model:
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
        rated_power: 额定功率 (kW)
        rated_speed: 额定风速 (m/s)
        cut_in_speed: 切入风速 (m/s)
        cut_out_speed: 切出风速 (m/s)
        efficiency: 发电机效率
    
    Returns:
        输出功率 (kW)
    """
    if wind_speed < cut_in_speed or wind_speed > cut_out_speed:
        return 0.0
    elif wind_speed < rated_speed:
        # 立方关系区间
        return rated_power * efficiency * (wind_speed / rated_speed) ** 3
    else:
        # 额定功率区间
        return rated_power * efficiency


def turbine_power_curve_vectorized(
    wind_speeds: np.ndarray,
    rated_power: float,
    rated_speed: float,
    cut_in_speed: float = 3.0,
    cut_out_speed: float = 25.0,
    efficiency: float = 0.97
) -> np.ndarray:
    """
    向量化计算风机功率曲线
    
    Args:
        wind_speeds: 风速数组 (m/s)
        rated_power: 额定功率 (kW)
        rated_speed: 额定风速 (m/s)
        cut_in_speed: 切入风速 (m/s)
        cut_out_speed: 切出风速 (m/s)
        efficiency: 发电机效率
    
    Returns:
        功率数组 (kW)
    """
    power = np.zeros_like(wind_speeds, dtype=float)
    
    # 立方区间
    cubic_mask = (wind_speeds >= cut_in_speed) & (wind_speeds < rated_speed)
    power[cubic_mask] = rated_power * efficiency * (wind_speeds[cubic_mask] / rated_speed) ** 3
    
    # 额定功率区间
    rated_mask = (wind_speeds >= rated_speed) & (wind_speeds <= cut_out_speed)
    power[rated_mask] = rated_power * efficiency
    
    return power


def annual_energy_production(
    avg_wind_speed: float,
    rated_power: float,
    rated_speed: float,
    cut_in_speed: float = 3.0,
    cut_out_speed: float = 25.0,
    efficiency: float = 0.97,
    weibull_k: float = 2.0,
    availability: float = 0.97,
    hours_per_year: float = 8760.0
) -> float:
    """
    计算年发电量 (基于Weibull分布)
    
    Annual Energy Production Formula:
    ─────────────────────────────────────────────────────────
                    ∞
    AEP = T × η_a × ∫ P(v) × f(v) dv  (kWh)
                    0
    
    其中Weibull概率密度函数:
           k   ⎛ v ⎞^(k-1)     ⎛ v ⎞^k
    f(v) = ─ × ⎜───⎟     × exp⎜-⎜───⎟  ⎟
           A   ⎝ A ⎠          ⎝ ⎝ A ⎠  ⎠
    
    Weibull尺度因子与平均风速关系:
    A = v_mean / Γ(1 + 1/k)
    ─────────────────────────────────────────────────────────
    
    Args:
        avg_wind_speed: 年平均风速 (m/s)
        rated_power: 额定功率 (kW)
        rated_speed: 额定风速 (m/s)
        cut_in_speed: 切入风速 (m/s)
        cut_out_speed: 切出风速 (m/s)
        efficiency: 发电机效率
        weibull_k: Weibull形状因子
        availability: 风机可用率
        hours_per_year: 年小时数
    
    Returns:
        年发电量 (kWh)
    """
    # 计算Weibull尺度因子 A
    # A = v_mean / Γ(1 + 1/k)
    weibull_a = avg_wind_speed / special.gamma(1 + 1 / weibull_k)
    
    # 数值积分计算期望功率
    wind_speeds = np.linspace(0, 30, 1000)
    
    # Weibull概率密度
    pdf = (weibull_k / weibull_a) * (wind_speeds / weibull_a) ** (weibull_k - 1) * \
          np.exp(-(wind_speeds / weibull_a) ** weibull_k)
    
    # 功率曲线
    power = turbine_power_curve_vectorized(
        wind_speeds, rated_power, rated_speed, 
        cut_in_speed, cut_out_speed, efficiency
    )
    
    # 期望功率 (kW)
    expected_power = _np_trapz(power * pdf, wind_speeds)
    
    # 年发电量 (kWh)
    aep = expected_power * hours_per_year * availability
    
    return aep


def capacity_factor(
    aep: float,
    rated_power: float,
    hours_per_year: float = 8760.0
) -> float:
    """
    计算容量系数
    
    Capacity Factor Formula:
    ─────────────────────────────────────────────────────────
              AEP
    CF = ────────────────
         P_rated × 8760
    ─────────────────────────────────────────────────────────
    
    Args:
        aep: 年发电量 (kWh)
        rated_power: 额定功率 (kW)
        hours_per_year: 年小时数
    
    Returns:
        容量系数 (0-1)
    """
    return aep / (rated_power * hours_per_year)


def equivalent_full_load_hours(
    aep: float,
    rated_power: float
) -> float:
    """
    计算等效满发小时数
    
    Equivalent Full Load Hours:
    ─────────────────────────────────────────────────────────
              AEP
    EFLH = ─────────  (hours)
           P_rated
    ─────────────────────────────────────────────────────────
    
    Args:
        aep: 年发电量 (kWh)
        rated_power: 额定功率 (kW)
    
    Returns:
        等效满发小时数 (h)
    """
    return aep / rated_power


def thrust_coefficient(
    wind_speed: float,
    rated_speed: float,
    ct_rated: float = 0.85
) -> float:
    """
    计算推力系数
    
    Thrust Coefficient Model:
    ─────────────────────────────────────────────────────────
           ⎧ C_T,rated,                  v < v_rated
    C_T = ⎨
           ⎩ C_T,rated × (v_rated/v)²,   v ≥ v_rated
    ─────────────────────────────────────────────────────────
    
    Args:
        wind_speed: 风速 (m/s)
        rated_speed: 额定风速 (m/s)
        ct_rated: 额定推力系数
    
    Returns:
        推力系数
    """
    if wind_speed < rated_speed:
        return ct_rated
    else:
        return ct_rated * (rated_speed / wind_speed) ** 2


def betz_limit() -> float:
    """
    贝兹极限 - 理论最大风能转换效率
    
    Betz Limit:
    ─────────────────────────────────────────────────────────
                16
    C_p,max = ───── ≈ 0.593 (59.3%)
               27
    ─────────────────────────────────────────────────────────
    
    Returns:
        贝兹极限值
    """
    return 16 / 27


if __name__ == "__main__":
    # 测试风速高度换算
    v_100 = 7.0  # 100m高度风速
    v_110 = wind_speed_height_correction(v_100, 100, 110, 0.143)
    print(f"100m风速 {v_100} m/s -> 110m风速 {v_110:.3f} m/s")
    print(f"换算系数: {v_110/v_100:.4f}")
    
    # 测试风功率密度
    wpd = wind_power_density(7.0)
    print(f"\n7 m/s 风功率密度: {wpd:.1f} W/m²")
    
    # 测试风机功率输出
    power = turbine_power_output(8.0, 5000, 10.2)
    print(f"\n8 m/s 风速下 EN-200/5.0 输出功率: {power:.0f} kW")
    
    # 测试年发电量
    aep = annual_energy_production(7.0, 5000, 10.2)
    print(f"\n年平均风速 7 m/s, 年发电量: {aep/1e6:.2f} GWh")
    print(f"等效满发小时数: {equivalent_full_load_hours(aep, 5000):.0f} h")
