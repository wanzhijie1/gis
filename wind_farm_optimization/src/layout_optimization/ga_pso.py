"""
改进GA-PSO混合算法 - 风机布局优化
Improved GA-PSO Hybrid Algorithm for Turbine Layout Optimization

结合遗传算法(GA)的全局搜索能力和粒子群优化(PSO)的局部寻优能力

参考: 王浩波《风电场选址与复杂地形风电机组布局优化方法研究》
"""

import numpy as np
from typing import List, Tuple, Callable, Optional, Dict
from dataclasses import dataclass
from copy import deepcopy
import random

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import GAPSO, LAYOUT_CONSTRAINTS


@dataclass
class Particle:
    """粒子 (GA-PSO个体)"""
    position: np.ndarray       # 位置 (风机坐标)
    velocity: np.ndarray       # 速度
    fitness: float = float('inf')  # 适应度 (越小越好)
    pbest_position: np.ndarray = None  # 个体最优位置
    pbest_fitness: float = float('inf')  # 个体最优适应度
    
    def __post_init__(self):
        if self.pbest_position is None:
            self.pbest_position = self.position.copy()


class GAPSOOptimizer:
    """
    改进GA-PSO混合算法优化器
    
    算法特点:
    ─────────────────────────────────────────────────────────
    1. GA部分: 选择、交叉、变异操作，保持种群多样性
    2. PSO部分: 速度-位置更新，快速局部收敛
    3. 自适应参数: 惯性权重和变异率随迭代动态调整
    4. 精英保留: 保留最优个体避免退化
    ─────────────────────────────────────────────────────────
    
    优化目标: 最小化度电成本 (LCOE)
    
    LCOE目标函数:
    ─────────────────────────────────────────────────────────
                  总成本
    LCOE = ─────────────────
                总发电量
    
    其中:
    - 总成本 = 建设成本 + 运维成本 + 传输成本
    - 总发电量考虑尾流损失
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        num_turbines: int = 8,
        farm_bounds: Tuple[float, float, float, float] = None,
        min_spacing: float = 1000.0,
        point_validator: Optional[Callable[[float, float], bool]] = None,
        point_repair: Optional[Callable[[float, float], Tuple[float, float]]] = None,
        population_size: int = 100,
        max_iterations: int = 500,
        crossover_rate: float = 0.85,
        mutation_rate_range: Tuple[float, float] = (0.05, 0.15),
        inertia_range: Tuple[float, float] = (0.45, 0.80),
        c1: float = 2.0,
        c2: float = 2.0,
        seed: Optional[int] = None
    ):
        """
        初始化GA-PSO优化器
        
        Args:
            num_turbines: 风机数量
            farm_bounds: 风电场边界 (x_min, x_max, y_min, y_max) (m)
            min_spacing: 风机最小间距 (m)
            point_validator: 单点可行性判断函数，返回 True 表示该点允许放置风机
            point_repair: 单点修复函数，将点投影/修复到允许区域
            population_size: 种群规模
            max_iterations: 最大迭代次数
            crossover_rate: 交叉率
            mutation_rate_range: 变异率范围 (min, max)
            inertia_range: 惯性权重范围 (min, max)
            c1: 认知系数
            c2: 社会系数
            seed: 随机种子
        """
        self.num_turbines = num_turbines
        self.min_spacing = min_spacing
        self.point_validator = point_validator
        self.point_repair = point_repair
        self.population_size = population_size
        self.max_iterations = max_iterations
        self.crossover_rate = crossover_rate
        self.mutation_rate_min, self.mutation_rate_max = mutation_rate_range
        self.inertia_min, self.inertia_max = inertia_range
        self.c1 = c1
        self.c2 = c2
        
        # 边界 (默认4km x 4km)
        if farm_bounds is None:
            farm_bounds = (0, 4000, 0, 4000)
        self.x_min, self.x_max, self.y_min, self.y_max = farm_bounds
        
        # 随机种子
        if seed is not None:
            np.random.seed(seed)
            random.seed(seed)
        
        # 目标函数 (外部设置)
        self.fitness_function = None
        
        # 全局最优
        self.gbest_position = None
        self.gbest_fitness = float('inf')
        
        # 历史记录
        self.history = []
    
    def set_fitness_function(self, func: Callable[[np.ndarray], float]):
        """
        设置适应度函数
        
        函数签名: fitness_func(positions) -> float
        positions: shape (num_turbines, 2), 每行为(x, y)坐标
        返回值越小越好
        
        Args:
            func: 适应度函数
        """
        self.fitness_function = func
    
    def _generate_valid_position(self, existing_positions: List[np.ndarray] = None) -> np.ndarray:
        """
        生成满足间距约束的有效位置
        
        Args:
            existing_positions: 已有的位置列表
        
        Returns:
            有效的(x, y)坐标
        """
        max_attempts = 1000
        
        for _ in range(max_attempts):
            x = np.random.uniform(self.x_min, self.x_max)
            y = np.random.uniform(self.y_min, self.y_max)
            if self.point_repair is not None:
                x, y = self.point_repair(float(x), float(y))
            if self.point_validator is not None and not self.point_validator(float(x), float(y)):
                continue
            
            if existing_positions is None or len(existing_positions) == 0:
                return np.array([x, y])
            
            # 检查间距约束
            valid = True
            for pos in existing_positions:
                dist = np.sqrt((x - pos[0])**2 + (y - pos[1])**2)
                if dist < self.min_spacing:
                    valid = False
                    break
            
            if valid:
                return np.array([x, y])
        
        # 如果无法找到有效位置，返回随机位置
        x = np.random.uniform(self.x_min, self.x_max)
        y = np.random.uniform(self.y_min, self.y_max)
        if self.point_repair is not None:
            x, y = self.point_repair(float(x), float(y))
        return np.array([x, y])
    
    def initialize_population(self) -> List[Particle]:
        """
        初始化种群
        
        确保初始布局满足间距约束
        
        Returns:
            粒子列表
        """
        population = []
        
        for _ in range(self.population_size):
            positions = []
            
            for _ in range(self.num_turbines):
                pos = self._generate_valid_position(positions)
                positions.append(pos)
            
            position = np.array(positions)  # shape: (num_turbines, 2)
            velocity = np.random.uniform(-100, 100, position.shape)
            
            particle = Particle(
                position=position,
                velocity=velocity,
                pbest_position=position.copy()
            )
            
            population.append(particle)
        
        return population
    
    def evaluate_population(self, population: List[Particle]):
        """
        评估种群适应度
        
        Args:
            population: 粒子列表
        """
        for particle in population:
            fitness = self.fitness_function(particle.position)
            particle.fitness = fitness
            
            # 更新个体最优
            if fitness < particle.pbest_fitness:
                particle.pbest_fitness = fitness
                particle.pbest_position = particle.position.copy()
            
            # 更新全局最优
            if fitness < self.gbest_fitness:
                self.gbest_fitness = fitness
                self.gbest_position = particle.position.copy()
    
    def check_constraints(self, position: np.ndarray) -> bool:
        """
        检查约束条件
        
        约束:
        1. 边界约束: 所有风机在风电场范围内
        2. 间距约束: 任意两台风机间距 >= min_spacing
        
        Args:
            position: 风机位置数组 (num_turbines, 2)
        
        Returns:
            是否满足所有约束
        """
        # 边界约束
        if np.any(position[:, 0] < self.x_min) or np.any(position[:, 0] > self.x_max):
            return False
        if np.any(position[:, 1] < self.y_min) or np.any(position[:, 1] > self.y_max):
            return False
        if self.point_validator is not None:
            for i in range(len(position)):
                if not self.point_validator(float(position[i, 0]), float(position[i, 1])):
                    return False
        
        # 间距约束
        for i in range(len(position)):
            for j in range(i + 1, len(position)):
                dist = np.sqrt(
                    (position[i, 0] - position[j, 0])**2 + 
                    (position[i, 1] - position[j, 1])**2
                )
                if dist < self.min_spacing:
                    return False
        
        return True
    
    def repair_position(self, position: np.ndarray) -> np.ndarray:
        """
        修复违反约束的位置
        
        修复策略:
        1. 边界约束: 裁剪到边界内
        2. 间距约束: 微调位置直到满足
        
        Args:
            position: 原始位置数组
        
        Returns:
            修复后的位置数组
        """
        repaired = position.copy()
        
        # 修复边界约束
        repaired[:, 0] = np.clip(repaired[:, 0], self.x_min, self.x_max)
        repaired[:, 1] = np.clip(repaired[:, 1], self.y_min, self.y_max)
        if self.point_repair is not None:
            for i in range(len(repaired)):
                rx, ry = self.point_repair(float(repaired[i, 0]), float(repaired[i, 1]))
                repaired[i, 0] = rx
                repaired[i, 1] = ry
        
        # 修复间距约束
        max_attempts = 100
        for attempt in range(max_attempts):
            violations = []
            
            for i in range(len(repaired)):
                for j in range(i + 1, len(repaired)):
                    dist = np.sqrt(
                        (repaired[i, 0] - repaired[j, 0])**2 + 
                        (repaired[i, 1] - repaired[j, 1])**2
                    )
                    if dist < self.min_spacing:
                        violations.append((i, j, dist))
            
            if not violations:
                break
            
            # 修复最严重的违反
            i, j, dist = min(violations, key=lambda x: x[2])
            
            # 沿连线方向分离两个风机
            direction = repaired[j] - repaired[i]
            direction_norm = np.linalg.norm(direction)
            if direction_norm > 0:
                direction = direction / direction_norm
            else:
                direction = np.array([1, 0])
            
            move_dist = (self.min_spacing - dist) / 2 + 10  # 多移动一点
            repaired[i] -= direction * move_dist
            repaired[j] += direction * move_dist
            
            # 再次裁剪到边界内
            repaired[:, 0] = np.clip(repaired[:, 0], self.x_min, self.x_max)
            repaired[:, 1] = np.clip(repaired[:, 1], self.y_min, self.y_max)
            if self.point_repair is not None:
                for k in range(len(repaired)):
                    rx, ry = self.point_repair(float(repaired[k, 0]), float(repaired[k, 1]))
                    repaired[k, 0] = rx
                    repaired[k, 1] = ry
        
        return repaired
    
    def adaptive_inertia_weight(self, iteration: int) -> float:
        """
        自适应惯性权重
        
        线性递减策略:
        ─────────────────────────────────────────────────────────
                                    iter
        ω = ω_max - (ω_max - ω_min) × ────────
                                    max_iter
        ─────────────────────────────────────────────────────────
        
        Args:
            iteration: 当前迭代次数
        
        Returns:
            惯性权重
        """
        return self.inertia_max - (self.inertia_max - self.inertia_min) * (
            iteration / self.max_iterations
        )
    
    def adaptive_mutation_rate(self, iteration: int) -> float:
        """
        自适应变异率
        
        前期高变异保持多样性，后期低变异精细搜索:
        ─────────────────────────────────────────────────────────
                                        iter
        P_m = P_m,max - (P_m,max - P_m,min) × ────────
                                        max_iter
        ─────────────────────────────────────────────────────────
        
        Args:
            iteration: 当前迭代次数
        
        Returns:
            变异率
        """
        return self.mutation_rate_max - (self.mutation_rate_max - self.mutation_rate_min) * (
            iteration / self.max_iterations
        )
    
    def pso_update(
        self, 
        particle: Particle, 
        inertia: float
    ) -> Particle:
        """
        PSO速度-位置更新
        
        速度更新公式:
        ─────────────────────────────────────────────────────────
        v_i(t+1) = ω × v_i(t) 
                 + c₁ × r₁ × (pbest_i - x_i(t))
                 + c₂ × r₂ × (gbest - x_i(t))
        
        位置更新公式:
        x_i(t+1) = x_i(t) + v_i(t+1)
        ─────────────────────────────────────────────────────────
        
        Args:
            particle: 粒子
            inertia: 惯性权重
        
        Returns:
            更新后的粒子
        """
        r1 = np.random.random(particle.position.shape)
        r2 = np.random.random(particle.position.shape)
        
        # 速度更新
        cognitive = self.c1 * r1 * (particle.pbest_position - particle.position)
        social = self.c2 * r2 * (self.gbest_position - particle.position)
        
        particle.velocity = inertia * particle.velocity + cognitive + social
        
        # 速度限制
        max_velocity = (self.x_max - self.x_min) * 0.1
        particle.velocity = np.clip(particle.velocity, -max_velocity, max_velocity)
        
        # 位置更新
        particle.position = particle.position + particle.velocity
        
        # 修复约束
        particle.position = self.repair_position(particle.position)
        
        return particle
    
    def ga_selection(
        self, 
        population: List[Particle], 
        tournament_size: int = 3
    ) -> Particle:
        """
        锦标赛选择
        
        Args:
            population: 种群
            tournament_size: 锦标赛规模
        
        Returns:
            选中的粒子
        """
        candidates = random.sample(population, tournament_size)
        return min(candidates, key=lambda p: p.fitness)
    
    def ga_crossover(
        self, 
        parent1: Particle, 
        parent2: Particle
    ) -> Tuple[Particle, Particle]:
        """
        均匀交叉
        
        对每个风机位置，以0.5概率从父代1或父代2继承
        
        Args:
            parent1, parent2: 父代粒子
        
        Returns:
            两个子代粒子
        """
        if random.random() > self.crossover_rate:
            return deepcopy(parent1), deepcopy(parent2)
        
        mask = np.random.random(self.num_turbines) > 0.5
        
        child1_pos = np.where(mask[:, np.newaxis], parent1.position, parent2.position)
        child2_pos = np.where(mask[:, np.newaxis], parent2.position, parent1.position)
        
        child1 = Particle(
            position=self.repair_position(child1_pos),
            velocity=np.random.uniform(-100, 100, child1_pos.shape)
        )
        child2 = Particle(
            position=self.repair_position(child2_pos),
            velocity=np.random.uniform(-100, 100, child2_pos.shape)
        )
        
        return child1, child2
    
    def ga_mutate(
        self, 
        particle: Particle, 
        mutation_rate: float
    ) -> Particle:
        """
        变异操作
        
        对每个风机，以变异率进行位置微调
        
        Args:
            particle: 粒子
            mutation_rate: 变异率
        
        Returns:
            变异后的粒子
        """
        mutated = deepcopy(particle)
        
        for i in range(self.num_turbines):
            if random.random() < mutation_rate:
                # 高斯变异
                sigma = (self.x_max - self.x_min) * 0.1
                mutated.position[i, 0] += np.random.normal(0, sigma)
                mutated.position[i, 1] += np.random.normal(0, sigma)
        
        # 修复约束
        mutated.position = self.repair_position(mutated.position)
        
        return mutated
    
    def optimize(self, verbose: bool = True) -> Tuple[np.ndarray, float, List[Dict]]:
        """
        执行GA-PSO优化
        
        Returns:
            (最优布局, 最优适应度, 优化历史)
        """
        if self.fitness_function is None:
            raise ValueError("请先设置适应度函数 (set_fitness_function)")
        
        if verbose:
            print("=" * 60)
            print("GA-PSO 风机布局优化")
            print("=" * 60)
            print(f"风机数量: {self.num_turbines}")
            print(f"种群规模: {self.population_size}")
            print(f"最大迭代: {self.max_iterations}")
            print(f"最小间距: {self.min_spacing}m")
            print("=" * 60)
        
        # 初始化种群
        population = self.initialize_population()
        self.evaluate_population(population)
        
        self.history = []
        
        for iteration in range(self.max_iterations):
            # 自适应参数
            inertia = self.adaptive_inertia_weight(iteration)
            mutation_rate = self.adaptive_mutation_rate(iteration)
            
            # PSO更新
            for particle in population:
                self.pso_update(particle, inertia)
            
            # GA操作: 生成子代
            offspring = []
            while len(offspring) < self.population_size:
                parent1 = self.ga_selection(population)
                parent2 = self.ga_selection(population)
                child1, child2 = self.ga_crossover(parent1, parent2)
                child1 = self.ga_mutate(child1, mutation_rate)
                child2 = self.ga_mutate(child2, mutation_rate)
                offspring.extend([child1, child2])
            
            offspring = offspring[:self.population_size]
            
            # 评估子代
            self.evaluate_population(offspring)
            
            # 合并并选择 (精英保留)
            combined = population + offspring
            combined.sort(key=lambda p: p.fitness)
            population = combined[:self.population_size]
            
            # 记录历史
            self.history.append({
                'iteration': iteration,
                'best_fitness': self.gbest_fitness,
                'avg_fitness': np.mean([p.fitness for p in population]),
                'inertia': inertia,
                'mutation_rate': mutation_rate
            })
            
            if verbose and iteration % 50 == 0:
                print(f"迭代 {iteration:4d} | "
                      f"最优适应度: {self.gbest_fitness:.6f} | "
                      f"平均适应度: {self.history[-1]['avg_fitness']:.6f}")
        
        if verbose:
            print("=" * 60)
            print(f"优化完成! 最优适应度: {self.gbest_fitness:.6f}")
            print("=" * 60)
        
        return self.gbest_position, self.gbest_fitness, self.history


if __name__ == "__main__":
    # 测试GA-PSO算法
    print("GA-PSO算法测试")
    
    # 简单的测试适应度函数 (最小化总距离)
    def test_fitness(positions):
        # 计算到中心的总距离 (简化的目标函数)
        center = np.array([2000, 2000])
        distances = np.sqrt(np.sum((positions - center)**2, axis=1))
        
        # 惩罚间距违反
        penalty = 0
        for i in range(len(positions)):
            for j in range(i+1, len(positions)):
                dist = np.sqrt(np.sum((positions[i] - positions[j])**2))
                if dist < 1000:
                    penalty += (1000 - dist) ** 2
        
        return distances.mean() + penalty * 0.001
    
    optimizer = GAPSOOptimizer(
        num_turbines=8,
        farm_bounds=(0, 4000, 0, 4000),
        min_spacing=1000,
        population_size=50,
        max_iterations=100,
        seed=42
    )
    
    optimizer.set_fitness_function(test_fitness)
    
    best_layout, best_fitness, history = optimizer.optimize(verbose=True)
    
    print("\n最优布局:")
    for i, pos in enumerate(best_layout):
        print(f"  风机 {i+1}: ({pos[0]:.0f}, {pos[1]:.0f})")
