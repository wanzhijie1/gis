"""
风电场选址评分系统
Site Selection Scoring System

基于两个核心指标进行评分:
1. 风速/发电功率 (权重 0.6)
2. 到最近接入站距离 (权重 0.4)
"""

import numpy as np
import pandas as pd
from typing import Tuple, Dict, List, Optional
from dataclasses import dataclass

import sys
from pathlib import Path
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import SCORING


@dataclass
class SiteScore:
    """场址评分结果"""
    latitude: float
    longitude: float
    wind_speed: float
    distance_to_substation: float
    wind_score: float
    distance_score: float
    total_score: float
    nearest_substation: str


class SiteScorer:
    """
    风电场选址评分器
    
    评分体系:
    ─────────────────────────────────────────────────────────
    综合得分 = w₁ × 风速评分 + w₂ × 接入站距离评分
    
    其中:
    - w₁ = 0.6 (风速权重)
    - w₂ = 0.4 (接入站距离权重)
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        wind_weight: float = 0.6,
        distance_weight: float = 0.4
    ):
        """
        初始化评分器
        
        Args:
            wind_weight: 风速权重
            distance_weight: 接入站距离权重
        """
        self.wind_weight = wind_weight
        self.distance_weight = distance_weight
        
        # 评分标准
        self.wind_speed_thresholds = [
            (8.0, float('inf'), 8),   # ≥8.0 m/s -> 8分
            (7.0, 8.0, 7),            # 7.0-8.0 m/s -> 7分
            (6.4, 7.0, 6),            # 6.4-7.0 m/s -> 6分
            (5.6, 6.4, 5),            # 5.6-6.4 m/s -> 5分
            (0, 5.6, 4),              # <5.6 m/s -> 4分
        ]
        
        self.distance_thresholds = [
            (0, 5, 8),           # 0-5 km -> 8分
            (5, 10, 7),          # 5-10 km -> 7分
            (10, 20, 6),         # 10-20 km -> 6分
            (20, 30, 5),         # 20-30 km -> 5分
            (30, 50, 4),         # 30-50 km -> 4分
            (50, float('inf'), 3),  # >50 km -> 3分
        ]
    
    def score_wind_speed(self, wind_speed: float) -> int:
        """
        风速评分
        
        评分标准 (基于论文表2.2):
        ─────────────────────────────────────────────────────
        风速 (m/s)    评分    适宜度
        ─────────────────────────────────────────────────────
        ≥ 8.0         8       很适宜
        7.0 ~ 8.0     7       适宜
        6.4 ~ 7.0     6       适宜
        5.6 ~ 6.4     5       边缘适宜
        < 5.6         4       不太适宜
        ─────────────────────────────────────────────────────
        
        Args:
            wind_speed: 风速 (m/s)
        
        Returns:
            评分 (4-8)
        """
        for low, high, score in self.wind_speed_thresholds:
            if low <= wind_speed < high:
                return score
        return 4  # 默认最低分
    
    def score_distance(self, distance: float) -> int:
        """
        接入站距离评分
        
        评分标准:
        ─────────────────────────────────────────────────────
        距离 (km)     评分    说明
        ─────────────────────────────────────────────────────
        0 ~ 5         8       最优
        5 ~ 10        7       很好
        10 ~ 20       6       良好
        20 ~ 30       5       一般
        30 ~ 50       4       较差
        > 50          3       不推荐
        ─────────────────────────────────────────────────────
        
        Args:
            distance: 到最近接入站距离 (km)
        
        Returns:
            评分 (3-8)
        """
        for low, high, score in self.distance_thresholds:
            if low <= distance < high:
                return score
        return 3  # 默认最低分
    
    def calculate_total_score(
        self, 
        wind_score: float, 
        distance_score: float
    ) -> float:
        """
        计算综合评分
        
        公式:
        ─────────────────────────────────────────────────────
        S_total = w₁ × S_wind + w₂ × S_distance
        
        其中: w₁ = 0.6, w₂ = 0.4
        ─────────────────────────────────────────────────────
        
        Args:
            wind_score: 风速评分
            distance_score: 距离评分
        
        Returns:
            综合评分
        """
        return self.wind_weight * wind_score + self.distance_weight * distance_score
    
    def score_site(
        self,
        latitude: float,
        longitude: float,
        wind_speed: float,
        distance: float,
        substation_name: str = ""
    ) -> SiteScore:
        """
        对单个场址进行评分
        
        Args:
            latitude: 纬度
            longitude: 经度
            wind_speed: 风速 (m/s)
            distance: 到最近接入站距离 (km)
            substation_name: 最近接入站名称
        
        Returns:
            SiteScore对象
        """
        wind_score = self.score_wind_speed(wind_speed)
        dist_score = self.score_distance(distance)
        total_score = self.calculate_total_score(wind_score, dist_score)
        
        return SiteScore(
            latitude=latitude,
            longitude=longitude,
            wind_speed=wind_speed,
            distance_to_substation=distance,
            wind_score=wind_score,
            distance_score=dist_score,
            total_score=total_score,
            nearest_substation=substation_name
        )
    
    def score_dataframe(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        对DataFrame中所有点进行评分
        
        Args:
            df: 包含wind_speed_110m, distance_to_substation列的DataFrame
        
        Returns:
            添加评分列的DataFrame
        """
        # 向量化评分
        df = df.copy()
        
        # 风速评分
        df['wind_score'] = df['wind_speed_110m'].apply(self.score_wind_speed)
        
        # 距离评分
        df['distance_score'] = df['distance_to_substation'].apply(self.score_distance)
        
        # 综合评分
        df['total_score'] = (
            self.wind_weight * df['wind_score'] + 
            self.distance_weight * df['distance_score']
        )
        
        return df
    
    def normalize_scores(
        self, 
        df: pd.DataFrame,
        columns: List[str] = ['wind_speed_110m', 'distance_to_substation']
    ) -> pd.DataFrame:
        """
        归一化评分 (用于多目标优化)
        
        归一化公式:
        ─────────────────────────────────────────────────────
                    x - x_min
        x_norm = ──────────────
                  x_max - x_min
        
        对于距离 (越小越好), 使用: 1 - x_norm
        ─────────────────────────────────────────────────────
        
        Args:
            df: 数据DataFrame
            columns: 需要归一化的列
        
        Returns:
            添加归一化列的DataFrame
        """
        df = df.copy()
        
        # 风速归一化 (越大越好)
        if 'wind_speed_110m' in columns:
            v_min = df['wind_speed_110m'].min()
            v_max = df['wind_speed_110m'].max()
            df['wind_speed_norm'] = (df['wind_speed_110m'] - v_min) / (v_max - v_min)
        
        # 距离归一化 (越小越好, 所以取反)
        if 'distance_to_substation' in columns:
            d_min = df['distance_to_substation'].min()
            d_max = df['distance_to_substation'].max()
            df['distance_norm'] = 1 - (df['distance_to_substation'] - d_min) / (d_max - d_min)
        
        # 综合归一化得分
        df['normalized_score'] = (
            self.wind_weight * df['wind_speed_norm'] + 
            self.distance_weight * df['distance_norm']
        )
        
        return df
    
    def get_top_sites(
        self, 
        df: pd.DataFrame, 
        n: int = 100,
        min_spacing_km: float = 5.0
    ) -> pd.DataFrame:
        """
        获取评分最高的候选场址
        
        考虑场址间最小间距约束
        
        Args:
            df: 已评分的DataFrame
            n: 返回的场址数量
            min_spacing_km: 场址间最小间距 (km)
        
        Returns:
            Top-N场址DataFrame
        """
        from src.utils.geo_utils import haversine_distance
        
        # 按综合评分排序
        df_sorted = df.sort_values('total_score', ascending=False).reset_index(drop=True)
        
        selected = []
        selected_coords = []
        
        for _, row in df_sorted.iterrows():
            if len(selected) >= n:
                break
            
            lat, lon = row['latitude'], row['longitude']
            
            # 检查与已选场址的间距
            is_valid = True
            for s_lat, s_lon in selected_coords:
                dist = haversine_distance(lat, lon, s_lat, s_lon)
                if dist < min_spacing_km:
                    is_valid = False
                    break
            
            if is_valid:
                selected.append(row)
                selected_coords.append((lat, lon))
        
        return pd.DataFrame(selected)


class ClusterScorer:
    """
    聚类区域评分器
    
    用于评估潜在风电场区域的整体质量
    """
    
    def __init__(self, site_scorer: SiteScorer):
        """
        初始化
        
        Args:
            site_scorer: SiteScorer实例
        """
        self.site_scorer = site_scorer
    
    def score_cluster(
        self, 
        points: pd.DataFrame,
        farm_width: float = 4000,
        farm_height: float = 4000,
        min_points: int = 50
    ) -> Optional[Dict]:
        """
        评估聚类区域
        
        Args:
            points: 区域内所有点的DataFrame
            farm_width: 风电场宽度 (m)
            farm_height: 风电场高度 (m)
            min_points: 最小点数要求
        
        Returns:
            区域评分字典或None
        """
        if len(points) < min_points:
            return None
        
        # 计算区域中心
        center_lat = points['latitude'].mean()
        center_lon = points['longitude'].mean()
        
        # 计算平均指标
        avg_wind_speed = points['wind_speed_110m'].mean()
        avg_distance = points['distance_to_substation'].mean()
        
        # 计算评分
        wind_score = self.site_scorer.score_wind_speed(avg_wind_speed)
        dist_score = self.site_scorer.score_distance(avg_distance)
        total_score = self.site_scorer.calculate_total_score(wind_score, dist_score)
        
        # 计算风速稳定性 (标准差)
        wind_std = points['wind_speed_110m'].std()
        
        return {
            'center_lat': center_lat,
            'center_lon': center_lon,
            'avg_wind_speed': avg_wind_speed,
            'wind_std': wind_std,
            'avg_distance': avg_distance,
            'wind_score': wind_score,
            'distance_score': dist_score,
            'total_score': total_score,
            'point_count': len(points),
            'nearest_substation': points['nearest_substation'].mode().iloc[0] if 'nearest_substation' in points.columns else ''
        }


if __name__ == "__main__":
    # 测试评分系统
    scorer = SiteScorer()
    
    # 测试单点评分
    test_cases = [
        (7.5, 8, "高风速近接入站"),
        (6.0, 25, "中风速远接入站"),
        (8.5, 15, "很高风速中等距离"),
        (5.0, 5, "低风速近接入站"),
    ]
    
    print("评分测试:")
    print("-" * 60)
    for wind, dist, desc in test_cases:
        score = scorer.score_site(0, 0, wind, dist)
        print(f"{desc}:")
        print(f"  风速: {wind} m/s -> 评分: {score.wind_score}")
        print(f"  距离: {dist} km -> 评分: {score.distance_score}")
        print(f"  综合评分: {score.total_score:.2f}")
        print()
