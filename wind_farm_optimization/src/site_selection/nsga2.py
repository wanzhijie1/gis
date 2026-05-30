"""
改进NSGA-II算法 - 风电场选址优化
Improved NSGA-II Algorithm for Wind Farm Site Selection

多目标优化:
- 目标1: 最大化风速/发电功率
- 目标2: 最小化到接入站距离

参考: 王浩波《风电场选址与复杂地形风电机组布局优化方法研究》
"""

import numpy as np
import pandas as pd
from typing import List, Tuple, Callable, Optional
from dataclasses import dataclass
import random
from copy import deepcopy

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import NSGA2Params, PROJECT
from src.utils.geo_utils import haversine_distance


@dataclass
class Individual:
    """个体 - 表示一个风电场选址方案"""
    chromosome: np.ndarray      # 染色体 (场址索引数组)
    objectives: np.ndarray      # 目标函数值
    rank: int = 0               # Pareto等级
    crowding_distance: float = 0.0  # 拥挤度距离
    
    def __lt__(self, other):
        """比较运算符 - 用于排序"""
        if self.rank != other.rank:
            return self.rank < other.rank
        return self.crowding_distance > other.crowding_distance


class NSGA2Optimizer:
    """
    改进NSGA-II算法优化器
    
    算法流程:
    ─────────────────────────────────────────────────────────
    1. 初始化种群 P₀
    2. 非支配排序 + 拥挤度计算
    3. While (未达终止条件):
       a. 选择 (锦标赛选择)
       b. 交叉 (均匀交叉)
       c. 变异 (自适应变异)
       d. 合并父代和子代
       e. 非支配排序 + 拥挤度计算
       f. 精英保留选择下一代
    4. 返回Pareto前沿解
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        num_farms: Optional[int] = None,
        min_farm_spacing_km: float = 10.0,
        constraint_penalty: float = 100.0,
        population_size: int = 100,
        max_generations: int = 500,
        crossover_rate: float = 0.8,
        mutation_rate: float = 0.05,
        convergence_threshold: float = 1e-4,
        convergence_generations: int = 10,
        seed: Optional[int] = None
    ):
        """
        初始化NSGA-II优化器
        
        Args:
            num_farms: 风电场数量；未提供时使用项目默认值
            min_farm_spacing_km: 风电场间最小中心距离 (km)
            constraint_penalty: 约束惩罚系数，越大越不允许重叠/过近
            population_size: 种群规模
            max_generations: 最大迭代次数
            crossover_rate: 交叉率
            mutation_rate: 变异率
            convergence_threshold: 收敛阈值
            convergence_generations: 连续多少代达到阈值则终止
            seed: 随机种子
        """
        self.population_size = population_size
        self.max_generations = max_generations
        self.crossover_rate = crossover_rate
        self.mutation_rate = mutation_rate
        self.convergence_threshold = convergence_threshold
        self.convergence_generations = convergence_generations
        
        if seed is not None:
            np.random.seed(seed)
            random.seed(seed)
        
        # 数据和目标函数
        self.candidate_sites = None
        self.num_farms = num_farms if num_farms is not None else PROJECT.num_wind_farms
        self.min_farm_spacing_km = min_farm_spacing_km
        self.constraint_penalty = constraint_penalty
        self.objectives_history = []
    
    def set_candidate_sites(self, sites_df: pd.DataFrame):
        """
        设置候选场址
        
        Args:
            sites_df: 候选场址DataFrame
        """
        self.candidate_sites = sites_df.reset_index(drop=True)
        self.num_candidates = len(sites_df)
    
    def initialize_population(self) -> List[Individual]:
        """
        初始化种群
        
        编码方式: 整数编码
        - 染色体长度 = 风电场数量 (num_farms)
        - 每个基因 = 候选场址索引
        
        Returns:
            初始种群
        """
        population = []
        
        for _ in range(self.population_size):
            # 随机选择不重复的场址索引
            chromosome = np.random.choice(
                self.num_candidates, 
                size=self.num_farms, 
                replace=False
            )
            
            individual = Individual(
                chromosome=chromosome,
                objectives=np.zeros(2)
            )
            
            population.append(individual)
        
        return population
    
    def evaluate_objectives(self, individual: Individual) -> np.ndarray:
        """
        计算目标函数值
        
        目标函数:
        ─────────────────────────────────────────────────────────
        f₁ = -平均风速 (最小化 → 最大化风速)
        f₂ = 平均接入站距离 (最小化)
        ─────────────────────────────────────────────────────────
        
        Args:
            individual: 个体
        
        Returns:
            目标函数值数组 [f1, f2]
        """
        selected_sites = self.candidate_sites.iloc[individual.chromosome]
        
        # 目标1: 负的平均风速 (因为要最小化)
        avg_wind_speed = selected_sites['wind_speed_110m'].mean()
        f1 = -avg_wind_speed
        
        # 目标2: 平均接入站距离
        avg_distance = selected_sites['distance_to_substation'].mean()
        f2 = avg_distance

        # 约束惩罚: 风电场中心距离过近时，显著降低解的可行性
        spacing_penalty = self._calculate_spacing_penalty(selected_sites)
        f1 += spacing_penalty
        f2 += spacing_penalty
        
        return np.array([f1, f2])

    def _calculate_spacing_penalty(self, selected_sites: pd.DataFrame) -> float:
        """
        计算风电场间距约束惩罚。

        若两个候选场址的中心距离小于最小允许间距，则对两个目标同时施加惩罚，
        使重叠/过近的解在 Pareto 排序中被压制。
        """
        violation = 0.0
        records = selected_sites[['latitude', 'longitude']].to_dict('records')
        for i in range(len(records)):
            for j in range(i + 1, len(records)):
                dist = haversine_distance(
                    records[i]['latitude'],
                    records[i]['longitude'],
                    records[j]['latitude'],
                    records[j]['longitude'],
                )
                if dist < self.min_farm_spacing_km:
                    violation += (self.min_farm_spacing_km - dist)
        return self.constraint_penalty * violation
    
    def evaluate_population(self, population: List[Individual]):
        """评估整个种群"""
        for ind in population:
            ind.objectives = self.evaluate_objectives(ind)
    
    def dominates(self, obj1: np.ndarray, obj2: np.ndarray) -> bool:
        """
        判断obj1是否支配obj2
        
        支配关系定义:
        ─────────────────────────────────────────────────────────
        A dominates B (A ≻ B) 当且仅当:
        1. 对所有目标: f_i(A) ≤ f_i(B)
        2. 至少存在一个目标: f_j(A) < f_j(B)
        ─────────────────────────────────────────────────────────
        
        Args:
            obj1, obj2: 两个目标函数值数组
        
        Returns:
            obj1是否支配obj2
        """
        all_leq = np.all(obj1 <= obj2)
        any_lt = np.any(obj1 < obj2)
        return all_leq and any_lt
    
    def fast_nondominated_sort(self, population: List[Individual]) -> List[List[int]]:
        """
        快速非支配排序
        
        算法复杂度: O(MN²), M为目标数, N为种群规模
        
        Returns:
            按Pareto等级分组的索引列表
        """
        n = len(population)
        domination_count = np.zeros(n, dtype=int)  # 被支配次数
        dominated_set = [[] for _ in range(n)]     # 支配集合
        fronts = [[]]
        
        # 计算支配关系
        for i in range(n):
            for j in range(n):
                if i == j:
                    continue
                if self.dominates(population[i].objectives, population[j].objectives):
                    dominated_set[i].append(j)
                elif self.dominates(population[j].objectives, population[i].objectives):
                    domination_count[i] += 1
            
            # 如果不被任何个体支配, 则属于第一前沿
            if domination_count[i] == 0:
                population[i].rank = 0
                fronts[0].append(i)
        
        # 构建后续前沿
        current_front = 0
        while fronts[current_front]:
            next_front = []
            for i in fronts[current_front]:
                for j in dominated_set[i]:
                    domination_count[j] -= 1
                    if domination_count[j] == 0:
                        population[j].rank = current_front + 1
                        next_front.append(j)
            current_front += 1
            fronts.append(next_front)
        
        return fronts[:-1]  # 移除最后的空列表
    
    def calculate_crowding_distance(
        self, 
        population: List[Individual], 
        front: List[int]
    ):
        """
        计算拥挤度距离
        
        拥挤度距离公式:
        ─────────────────────────────────────────────────────────
                    M   f_m(i+1) - f_m(i-1)
        d_i = Σ   ─────────────────────────
              m=1    f_m^max - f_m^min
        
        边界点距离设为无穷大
        ─────────────────────────────────────────────────────────
        
        Args:
            population: 种群
            front: 前沿索引列表
        """
        if len(front) <= 2:
            for idx in front:
                population[idx].crowding_distance = float('inf')
            return
        
        n_obj = len(population[0].objectives)
        
        # 初始化拥挤度
        for idx in front:
            population[idx].crowding_distance = 0
        
        # 对每个目标计算拥挤度
        for m in range(n_obj):
            # 按目标m排序
            sorted_front = sorted(front, key=lambda x: population[x].objectives[m])
            
            # 边界点设为无穷大
            population[sorted_front[0]].crowding_distance = float('inf')
            population[sorted_front[-1]].crowding_distance = float('inf')
            
            # 计算目标范围
            obj_range = (population[sorted_front[-1]].objectives[m] - 
                        population[sorted_front[0]].objectives[m])
            
            if obj_range == 0:
                continue
            
            # 计算中间点的拥挤度
            for i in range(1, len(sorted_front) - 1):
                population[sorted_front[i]].crowding_distance += (
                    (population[sorted_front[i+1]].objectives[m] - 
                     population[sorted_front[i-1]].objectives[m]) / obj_range
                )
    
    def tournament_selection(
        self, 
        population: List[Individual], 
        tournament_size: int = 2
    ) -> Individual:
        """
        锦标赛选择
        
        选择规则:
        1. 优先选择Pareto等级低的
        2. 等级相同时选择拥挤度大的
        
        Args:
            population: 种群
            tournament_size: 锦标赛规模
        
        Returns:
            选中的个体
        """
        candidates = random.sample(population, tournament_size)
        return min(candidates)  # 使用Individual.__lt__比较
    
    def crossover(
        self, 
        parent1: Individual, 
        parent2: Individual
    ) -> Tuple[Individual, Individual]:
        """
        均匀交叉
        
        交叉操作:
        ─────────────────────────────────────────────────────────
        对每个基因位置, 以0.5概率从父代1或父代2继承
        确保子代不包含重复场址
        ─────────────────────────────────────────────────────────
        
        Args:
            parent1, parent2: 父代个体
        
        Returns:
            两个子代个体
        """
        if random.random() > self.crossover_rate:
            return deepcopy(parent1), deepcopy(parent2)
        
        # 合并父代基因
        all_genes = np.union1d(parent1.chromosome, parent2.chromosome)
        
        # 如果基因不够, 随机补充
        if len(all_genes) < 2 * self.num_farms:
            available = np.setdiff1d(
                np.arange(self.num_candidates), 
                all_genes
            )
            additional = np.random.choice(
                available, 
                size=2 * self.num_farms - len(all_genes),
                replace=False
            )
            all_genes = np.concatenate([all_genes, additional])
        
        # 打乱并分配
        np.random.shuffle(all_genes)
        
        child1 = Individual(
            chromosome=all_genes[:self.num_farms].copy(),
            objectives=np.zeros(2)
        )
        child2 = Individual(
            chromosome=all_genes[self.num_farms:2*self.num_farms].copy(),
            objectives=np.zeros(2)
        )
        
        return child1, child2
    
    def mutate(self, individual: Individual, generation: int) -> Individual:
        """
        自适应变异
        
        变异策略:
        ─────────────────────────────────────────────────────────
        变异率随代数自适应调整:
        P_m = P_m,max - (P_m,max - P_m,min) × (gen / max_gen)
        
        变异操作: 随机替换一个场址
        ─────────────────────────────────────────────────────────
        
        Args:
            individual: 个体
            generation: 当前代数
        
        Returns:
            变异后的个体
        """
        # 自适应变异率
        pm_max = 0.15
        pm_min = 0.01
        adaptive_rate = pm_max - (pm_max - pm_min) * (generation / self.max_generations)
        
        mutated = deepcopy(individual)
        
        for i in range(len(mutated.chromosome)):
            if random.random() < adaptive_rate:
                # 获取可用场址
                available = np.setdiff1d(
                    np.arange(self.num_candidates),
                    mutated.chromosome
                )
                if len(available) > 0:
                    mutated.chromosome[i] = np.random.choice(available)
        
        return mutated
    
    def create_offspring(
        self, 
        population: List[Individual], 
        generation: int
    ) -> List[Individual]:
        """
        生成子代种群
        
        Args:
            population: 父代种群
            generation: 当前代数
        
        Returns:
            子代种群
        """
        offspring = []
        
        while len(offspring) < self.population_size:
            # 选择
            parent1 = self.tournament_selection(population)
            parent2 = self.tournament_selection(population)
            
            # 交叉
            child1, child2 = self.crossover(parent1, parent2)
            
            # 变异
            child1 = self.mutate(child1, generation)
            child2 = self.mutate(child2, generation)
            
            offspring.extend([child1, child2])
        
        return offspring[:self.population_size]
    
    def select_next_generation(
        self, 
        combined: List[Individual]
    ) -> List[Individual]:
        """
        选择下一代 (精英保留)
        
        选择策略:
        ─────────────────────────────────────────────────────────
        1. 非支配排序
        2. 按等级依次填充
        3. 最后一个等级按拥挤度选择
        ─────────────────────────────────────────────────────────
        
        Args:
            combined: 合并的父代+子代种群
        
        Returns:
            下一代种群
        """
        fronts = self.fast_nondominated_sort(combined)
        
        next_gen = []
        front_idx = 0
        
        while len(next_gen) + len(fronts[front_idx]) <= self.population_size:
            # 计算拥挤度
            self.calculate_crowding_distance(combined, fronts[front_idx])
            
            # 添加整个前沿
            for idx in fronts[front_idx]:
                next_gen.append(combined[idx])
            
            front_idx += 1
            if front_idx >= len(fronts):
                break
        
        # 如果还需要更多个体
        if len(next_gen) < self.population_size and front_idx < len(fronts):
            # 计算最后一个前沿的拥挤度
            self.calculate_crowding_distance(combined, fronts[front_idx])
            
            # 按拥挤度排序
            remaining = sorted(
                fronts[front_idx],
                key=lambda x: combined[x].crowding_distance,
                reverse=True
            )
            
            # 填充剩余位置
            for idx in remaining:
                if len(next_gen) >= self.population_size:
                    break
                next_gen.append(combined[idx])
        
        return next_gen
    
    def check_convergence(self, generation: int) -> bool:
        """
        检查是否收敛
        
        收敛条件:
        连续N代Pareto前沿变化小于阈值
        
        Args:
            generation: 当前代数
        
        Returns:
            是否收敛
        """
        if len(self.objectives_history) < self.convergence_generations:
            return False
        
        recent = self.objectives_history[-self.convergence_generations:]
        
        # 计算相邻代之间的差异
        diffs = []
        for i in range(1, len(recent)):
            diff = np.abs(recent[i] - recent[i-1]).mean()
            diffs.append(diff)
        
        return max(diffs) < self.convergence_threshold
    
    def optimize(self, verbose: bool = True) -> Tuple[List[Individual], List[dict]]:
        """
        执行优化
        
        Returns:
            (Pareto前沿个体列表, 优化历史)
        """
        if self.candidate_sites is None:
            raise ValueError("请先设置候选场址 (set_candidate_sites)")
        
        if verbose:
            print("=" * 60)
            print("NSGA-II 风电场选址优化")
            print("=" * 60)
            print(f"种群规模: {self.population_size}")
            print(f"最大代数: {self.max_generations}")
            print(f"候选场址数: {self.num_candidates}")
            print(f"选择风电场数: {self.num_farms}")
            print("=" * 60)
        
        # 初始化种群
        population = self.initialize_population()
        self.evaluate_population(population)
        
        history = []
        
        for generation in range(self.max_generations):
            # 非支配排序
            fronts = self.fast_nondominated_sort(population)
            
            # 记录Pareto前沿
            pareto_front = [population[i] for i in fronts[0]]
            pareto_objectives = np.array([ind.objectives for ind in pareto_front])
            self.objectives_history.append(pareto_objectives.mean(axis=0))
            
            # 记录历史
            history.append({
                'generation': generation,
                'pareto_size': len(pareto_front),
                'avg_wind_speed': -pareto_objectives[:, 0].mean(),
                'avg_distance': pareto_objectives[:, 1].mean()
            })
            
            if verbose and generation % 50 == 0:
                print(f"代 {generation:4d} | "
                      f"Pareto解数: {len(pareto_front):3d} | "
                      f"平均风速: {-pareto_objectives[:, 0].mean():.2f} m/s | "
                      f"平均距离: {pareto_objectives[:, 1].mean():.2f} km")
            
            # 检查收敛
            if self.check_convergence(generation):
                if verbose:
                    print(f"\n在第 {generation} 代收敛")
                break
            
            # 生成子代
            offspring = self.create_offspring(population, generation)
            self.evaluate_population(offspring)
            
            # 合并并选择
            combined = population + offspring
            population = self.select_next_generation(combined)
        
        # 最终非支配排序
        fronts = self.fast_nondominated_sort(population)
        pareto_front = [population[i] for i in fronts[0]]
        
        if verbose:
            print("=" * 60)
            print(f"优化完成! Pareto解数量: {len(pareto_front)}")
            print("=" * 60)
        
        return pareto_front, history
    
    def get_best_solutions(
        self, 
        pareto_front: List[Individual], 
        n: int = 3,
        method: str = 'weighted'
    ) -> List[dict]:
        """
        从Pareto前沿选择最佳解
        
        选择方法:
        1. weighted: 加权评分法
        2. topsis: TOPSIS法
        3. compromise: 妥协解法
        
        Args:
            pareto_front: Pareto前沿
            n: 返回的解数量
            method: 选择方法
        
        Returns:
            最佳解列表
        """
        solutions = []
        
        # 计算加权得分
        for ind in pareto_front:
            sites = self.candidate_sites.iloc[ind.chromosome]
            
            avg_wind = sites['wind_speed_110m'].mean()
            avg_dist = sites['distance_to_substation'].mean()
            
            # 归一化
            all_wind = self.candidate_sites['wind_speed_110m']
            all_dist = self.candidate_sites['distance_to_substation']
            
            wind_norm = (avg_wind - all_wind.min()) / (all_wind.max() - all_wind.min())
            dist_norm = 1 - (avg_dist - all_dist.min()) / (all_dist.max() - all_dist.min())
            
            # 加权得分
            score = 0.6 * wind_norm + 0.4 * dist_norm
            
            solutions.append({
                'chromosome': ind.chromosome.tolist(),
                'sites': sites[['latitude', 'longitude', 'wind_speed_110m', 
                               'distance_to_substation', 'nearest_substation',
                               'total_score']].to_dict('records'),
                'avg_wind_speed': avg_wind,
                'avg_distance': avg_dist,
                'weighted_score': score
            })
        
        # 按得分排序
        solutions.sort(key=lambda x: x['weighted_score'], reverse=True)
        
        return solutions[:n]


if __name__ == "__main__":
    # 测试NSGA-II
    print("NSGA-II算法测试")
    
    # 创建模拟数据
    np.random.seed(42)
    n_sites = 500
    
    test_data = pd.DataFrame({
        'latitude': np.random.uniform(36.0, 37.0, n_sites),
        'longitude': np.random.uniform(112.0, 113.5, n_sites),
        'wind_speed_110m': np.random.uniform(5.0, 10.0, n_sites),
        'distance_to_substation': np.random.uniform(5.0, 50.0, n_sites),
        'nearest_substation': np.random.choice(['兴盛', '沁州', '侯堡'], n_sites)
    })
    
    optimizer = NSGA2Optimizer(
        num_farms=PROJECT.num_wind_farms,
        population_size=50,
        max_generations=100,
        seed=42
    )
    
    optimizer.set_candidate_sites(test_data)
    pareto_front, history = optimizer.optimize(verbose=True)
    
    # 获取最佳解
    best_solutions = optimizer.get_best_solutions(
        pareto_front, n=optimizer.num_farms
    )
    
    print("\n最佳解:")
    for i, sol in enumerate(best_solutions):
        print(f"\n方案 {i+1}:")
        print(f"  平均风速: {sol['avg_wind_speed']:.2f} m/s")
        print(f"  平均距离: {sol['avg_distance']:.2f} km")
        print(f"  综合得分: {sol['weighted_score']:.4f}")
