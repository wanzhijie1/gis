"""
Jensen尾流模型
Jensen Wake Model

用于计算风机之间的尾流效应

参考: N.O. Jensen, "A Note on Wind Generator Interaction", 1983
"""

import numpy as np
from typing import Tuple, List, Optional
from dataclasses import dataclass

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import WAKE_MODEL, TURBINE_5MW


@dataclass
class WakeEffect:
    """尾流效应结果"""
    wake_velocity: float      # 尾流区风速 (m/s)
    velocity_deficit: float   # 速度亏损 (m/s)
    deficit_ratio: float      # 亏损比例 (0-1)


class JensenWakeModel:
    """
    Jensen尾流模型 (单尾流)
    
    模型原理:
    ─────────────────────────────────────────────────────────
    假设尾流区呈线性扩展的锥形，尾流区风速沿下游方向
    逐渐恢复到自由流风速。
    
    尾流半径公式:
    R_w = R₀ + k × x
    
    尾流速度公式:
                    ⎡              ⎛   R₀  ⎞²⎤
    v_w = v₀ × ⎢1 - (1-√(1-C_T)) × ⎜───────⎟ ⎥
                    ⎣              ⎝R₀ + kx⎠ ⎦
    
    其中:
    - v₀: 自由流风速 (m/s)
    - v_w: 尾流区风速 (m/s)
    - R₀: 风轮半径 (m)
    - k: 尾流衰减系数 (陆地约0.075, 海上约0.04)
    - x: 下游距离 (m)
    - C_T: 推力系数
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        rotor_radius: float = 100.0,
        wake_decay_coeff: float = 0.075,
        thrust_coefficient: float = 0.85
    ):
        """
        初始化Jensen尾流模型
        
        Args:
            rotor_radius: 风轮半径 R₀ (m)
            wake_decay_coeff: 尾流衰减系数 k
            thrust_coefficient: 推力系数 C_T
        """
        self.R0 = rotor_radius
        self.k = wake_decay_coeff
        self.Ct = thrust_coefficient
        
        # 预计算常数
        self.sqrt_1_minus_ct = np.sqrt(1 - self.Ct)
        self.deficit_coeff = 1 - self.sqrt_1_minus_ct
    
    def wake_radius(self, downstream_distance: float) -> float:
        """
        计算尾流半径
        
        公式:
        ─────────────────────────────────────────────────────
        R_w(x) = R₀ + k × x
        ─────────────────────────────────────────────────────
        
        Args:
            downstream_distance: 下游距离 x (m)
        
        Returns:
            尾流半径 R_w (m)
        """
        return self.R0 + self.k * downstream_distance
    
    def velocity_deficit_ratio(self, downstream_distance: float) -> float:
        """
        计算速度亏损比例
        
        公式:
        ─────────────────────────────────────────────────────
                                  ⎛   R₀  ⎞²
        δ(x) = (1-√(1-C_T)) × ⎜───────⎟
                                  ⎝R₀ + kx⎠
        ─────────────────────────────────────────────────────
        
        Args:
            downstream_distance: 下游距离 x (m)
        
        Returns:
            速度亏损比例 δ (0-1)
        """
        if downstream_distance <= 0:
            return 0.0
        
        Rw = self.wake_radius(downstream_distance)
        return self.deficit_coeff * (self.R0 / Rw) ** 2
    
    def wake_velocity(
        self, 
        free_stream_velocity: float, 
        downstream_distance: float
    ) -> float:
        """
        计算尾流区风速
        
        公式:
        ─────────────────────────────────────────────────────
        v_w = v₀ × (1 - δ)
        ─────────────────────────────────────────────────────
        
        Args:
            free_stream_velocity: 自由流风速 v₀ (m/s)
            downstream_distance: 下游距离 x (m)
        
        Returns:
            尾流区风速 v_w (m/s)
        """
        deficit = self.velocity_deficit_ratio(downstream_distance)
        return free_stream_velocity * (1 - deficit)
    
    def is_in_wake(
        self,
        upstream_pos: Tuple[float, float],
        downstream_pos: Tuple[float, float],
        wind_direction: float
    ) -> Tuple[bool, float, float]:
        """
        判断下游风机是否在上游风机尾流区内
        
        Args:
            upstream_pos: 上游风机位置 (x, y) (m)
            downstream_pos: 下游风机位置 (x, y) (m)
            wind_direction: 风向角 (度, 0为北, 顺时针)
        
        Returns:
            (是否在尾流区, 下游距离, 横向偏移)
        """
        # 计算相对位置
        dx = downstream_pos[0] - upstream_pos[0]
        dy = downstream_pos[1] - upstream_pos[1]
        
        # 将风向转换为弧度 (气象风向 → 数学角度)
        # 气象风向: 0=北风(从北向南), 90=东风(从东向西)
        # 转换: 顺风方向为风向相反方向
        wind_rad = np.radians(wind_direction + 180)
        
        # 旋转坐标系, 使x轴指向风向
        cos_w = np.cos(wind_rad)
        sin_w = np.sin(wind_rad)
        
        # 沿风向的距离 (正为下游)
        downstream_dist = dx * cos_w + dy * sin_w
        
        # 垂直于风向的距离 (横向偏移)
        lateral_dist = abs(-dx * sin_w + dy * cos_w)
        
        # 判断是否在尾流区
        if downstream_dist <= 0:
            return False, 0, 0
        
        wake_r = self.wake_radius(downstream_dist)
        in_wake = lateral_dist < wake_r
        
        return in_wake, downstream_dist, lateral_dist
    
    def calculate_wake_effect(
        self,
        free_stream_velocity: float,
        upstream_pos: Tuple[float, float],
        downstream_pos: Tuple[float, float],
        wind_direction: float
    ) -> WakeEffect:
        """
        计算尾流效应
        
        Args:
            free_stream_velocity: 自由流风速 (m/s)
            upstream_pos: 上游风机位置 (x, y) (m)
            downstream_pos: 下游风机位置 (x, y) (m)
            wind_direction: 风向角 (度)
        
        Returns:
            WakeEffect对象
        """
        in_wake, downstream_dist, lateral_dist = self.is_in_wake(
            upstream_pos, downstream_pos, wind_direction
        )
        
        if not in_wake or downstream_dist <= 0:
            return WakeEffect(
                wake_velocity=free_stream_velocity,
                velocity_deficit=0,
                deficit_ratio=0
            )
        
        deficit_ratio = self.velocity_deficit_ratio(downstream_dist)
        
        # 考虑横向偏移的影响 (部分遮挡)
        wake_r = self.wake_radius(downstream_dist)
        if lateral_dist > 0:
            # 简化处理: 线性减小尾流影响
            overlap_factor = max(0, 1 - lateral_dist / wake_r)
            deficit_ratio *= overlap_factor
        
        wake_vel = free_stream_velocity * (1 - deficit_ratio)
        vel_deficit = free_stream_velocity - wake_vel
        
        return WakeEffect(
            wake_velocity=wake_vel,
            velocity_deficit=vel_deficit,
            deficit_ratio=deficit_ratio
        )


class MultiWakeModel:
    """
    多尾流叠加模型
    
    当下游风机受到多个上游风机尾流影响时，
    采用平方和根法叠加速度亏损。
    
    叠加公式 (平方和根法):
    ─────────────────────────────────────────────────────────
                    _______________
                   /   N
    v_eff = v₀ × √ 1 - Σ δᵢ²
                      i=1
    
    其中 δᵢ 为第i个上游风机造成的速度亏损比例
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(self, single_wake_model: JensenWakeModel):
        """
        初始化多尾流模型
        
        Args:
            single_wake_model: 单尾流模型实例
        """
        self.single_model = single_wake_model
    
    def calculate_effective_velocity(
        self,
        free_stream_velocity: float,
        turbine_positions: List[Tuple[float, float]],
        target_turbine_idx: int,
        wind_direction: float
    ) -> float:
        """
        计算目标风机的有效风速
        
        Args:
            free_stream_velocity: 自由流风速 (m/s)
            turbine_positions: 所有风机位置列表 [(x, y), ...]
            target_turbine_idx: 目标风机索引
            wind_direction: 风向角 (度)
        
        Returns:
            有效风速 (m/s)
        """
        target_pos = turbine_positions[target_turbine_idx]
        
        # 收集所有上游风机的速度亏损
        deficit_squares_sum = 0.0
        
        for i, pos in enumerate(turbine_positions):
            if i == target_turbine_idx:
                continue
            
            effect = self.single_model.calculate_wake_effect(
                free_stream_velocity, pos, target_pos, wind_direction
            )
            
            if effect.deficit_ratio > 0:
                deficit_squares_sum += effect.deficit_ratio ** 2
        
        # 平方和根法叠加
        combined_deficit = np.sqrt(deficit_squares_sum)
        combined_deficit = min(combined_deficit, 0.9)  # 限制最大亏损
        
        effective_velocity = free_stream_velocity * (1 - combined_deficit)
        
        return effective_velocity
    
    def calculate_all_effective_velocities(
        self,
        free_stream_velocity: float,
        turbine_positions: List[Tuple[float, float]],
        wind_direction: float
    ) -> List[float]:
        """
        计算所有风机的有效风速
        
        Args:
            free_stream_velocity: 自由流风速 (m/s)
            turbine_positions: 所有风机位置列表
            wind_direction: 风向角 (度)
        
        Returns:
            有效风速列表
        """
        return [
            self.calculate_effective_velocity(
                free_stream_velocity, turbine_positions, i, wind_direction
            )
            for i in range(len(turbine_positions))
        ]
    
    def calculate_wake_loss(
        self,
        free_stream_velocity: float,
        turbine_positions: List[Tuple[float, float]],
        wind_direction: float
    ) -> float:
        """
        计算总体尾流损失
        
        公式:
        ─────────────────────────────────────────────────────
                     Σ(v₀ - v_eff,i)
        Loss(%) = ────────────────── × 100%
                       N × v₀
        ─────────────────────────────────────────────────────
        
        Args:
            free_stream_velocity: 自由流风速 (m/s)
            turbine_positions: 所有风机位置列表
            wind_direction: 风向角 (度)
        
        Returns:
            尾流损失比例 (0-1)
        """
        effective_velocities = self.calculate_all_effective_velocities(
            free_stream_velocity, turbine_positions, wind_direction
        )
        
        total_deficit = sum(free_stream_velocity - v for v in effective_velocities)
        max_possible = len(turbine_positions) * free_stream_velocity
        
        return total_deficit / max_possible if max_possible > 0 else 0


if __name__ == "__main__":
    # 测试尾流模型
    print("Jensen尾流模型测试")
    print("=" * 60)
    
    model = JensenWakeModel(rotor_radius=100, wake_decay_coeff=0.075)
    
    # 测试不同下游距离的尾流效应
    v0 = 8.0  # 自由流风速
    distances = [200, 500, 1000, 1500, 2000]  # 1D, 2.5D, 5D, 7.5D, 10D
    
    print(f"自由流风速: {v0} m/s")
    print(f"风轮直径: {2*model.R0} m")
    print(f"尾流衰减系数: {model.k}")
    print()
    
    print("距离(m)  距离(D)  尾流半径(m)  速度亏损比  尾流风速(m/s)")
    print("-" * 60)
    
    for d in distances:
        Rw = model.wake_radius(d)
        deficit = model.velocity_deficit_ratio(d)
        vw = model.wake_velocity(v0, d)
        D_ratio = d / (2 * model.R0)
        print(f"{d:6.0f}    {D_ratio:4.1f}     {Rw:6.1f}        {deficit:.4f}       {vw:.2f}")
    
    print()
    print("多尾流叠加测试")
    print("-" * 60)
    
    multi_model = MultiWakeModel(model)
    
    # 模拟8台风机的布局
    positions = [
        (0, 0), (1200, 0), (2400, 0), (3600, 0),  # 第一排
        (600, 1000), (1800, 1000), (3000, 1000), (4200, 1000)  # 第二排
    ]
    
    wind_dir = 270  # 西风
    
    effective_velocities = multi_model.calculate_all_effective_velocities(
        v0, positions, wind_dir
    )
    
    print(f"风向: {wind_dir}° (西风)")
    print("\n风机  位置(m)        有效风速(m/s)  效率(%)")
    for i, (pos, v_eff) in enumerate(zip(positions, effective_velocities)):
        efficiency = v_eff / v0 * 100
        print(f"  {i+1}   ({pos[0]:4.0f}, {pos[1]:4.0f})    {v_eff:.2f}          {efficiency:.1f}")
    
    wake_loss = multi_model.calculate_wake_loss(v0, positions, wind_dir)
    print(f"\n总体尾流损失: {wake_loss*100:.2f}%")
