"""
风电场选址优化主程序
Site Selection Optimizer

整合评分系统和NSGA-II算法，提供完整的选址优化流程
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional, Any
from dataclasses import dataclass
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent.parent))

from config.params import PROJECT, SITE_CONSTRAINTS, LAYOUT_CONSTRAINTS
from src.utils.geo_utils import haversine_distance, get_bounding_box
from src.utils.optional_area import snap_lon_lat_to_polygon
from .scoring import SiteScorer, ClusterScorer
from .nsga2 import NSGA2Optimizer


@dataclass
class WindFarmSite:
    """风电场场址"""
    id: int
    center_lat: float
    center_lon: float
    min_lat: float
    max_lat: float
    min_lon: float
    max_lon: float
    avg_wind_speed: float
    avg_distance: float
    nearest_substation: str
    total_score: float
    point_count: int


class SiteSelectionOptimizer:
    """
    风电场选址优化器
    
    流程:
    ─────────────────────────────────────────────────────────
    1. 数据预处理和评分
    2. 候选区域筛选
    3. NSGA-II多目标优化
    4. 确定风电场边界
    5. 输出结果
    ─────────────────────────────────────────────────────────
    """
    
    def __init__(
        self,
        num_farms: int = 3,
        farm_width: float = 4000.0,
        farm_height: float = 4000.0,
        min_farm_spacing: float = 10.0,
        population_size: int = 100,
        max_generations: int = 500,
        optional_polygon: Optional[Any] = None,
    ):
        """
        初始化选址优化器
        
        Args:
            num_farms: 风电场数量
            farm_width: 风电场宽度 (m)
            farm_height: 风电场高度 (m)
            min_farm_spacing: 风电场间最小间距 (km)
            population_size: NSGA-II种群规模
            max_generations: 最大迭代次数
            optional_polygon: 可选开发区域 (shapely Polygon/MultiPolygon)，用于将中心点吸附到多边形内
        """
        self.num_farms = num_farms
        self.farm_width = farm_width
        self.farm_height = farm_height
        self.min_farm_spacing = min_farm_spacing
        
        # 初始化评分器
        self.scorer = SiteScorer()
        self.cluster_scorer = ClusterScorer(self.scorer)
        
        # 初始化NSGA-II优化器
        self.nsga2 = NSGA2Optimizer(
            num_farms=num_farms,
            min_farm_spacing_km=min_farm_spacing,
            population_size=population_size,
            max_generations=max_generations
        )
        
        # 数据
        self.data = None
        self.scored_data = None
        self.candidate_clusters = None
        self.selected_farms = None
        self.optional_polygon = optional_polygon
    
    def load_data(self, df: pd.DataFrame):
        """
        加载预处理后的数据
        
        Args:
            df: 预处理后的DataFrame
        """
        self.data = df.copy()
        print(f"加载数据: {len(df)} 个候选点")
    
    def score_all_sites(self) -> pd.DataFrame:
        """
        对所有候选点评分
        
        Returns:
            评分后的DataFrame
        """
        print("正在对所有候选点评分...")
        self.scored_data = self.scorer.score_dataframe(self.data)
        self.scored_data = self.scorer.normalize_scores(self.scored_data)
        
        print(f"评分完成:")
        print(f"  综合得分范围: {self.scored_data['total_score'].min():.2f} - "
              f"{self.scored_data['total_score'].max():.2f}")
        print(f"  平均得分: {self.scored_data['total_score'].mean():.2f}")
        
        return self.scored_data
    
    def identify_candidate_regions(
        self,
        grid_size: float = 0.05,
        min_score_threshold: Optional[float] = None,
        min_points_per_cell: int = 10
    ) -> List[Dict]:
        """
        识别候选区域
        
        方法: 网格划分 + 聚类分析
        
        Args:
            grid_size: 网格大小 (度)
            min_score_threshold: 最低评分阈值；为 None 时不过滤评分
            min_points_per_cell: 每个网格最少点数
        
        Returns:
            候选区域列表
        """
        if self.scored_data is None:
            self.score_all_sites()
        
        print(f"\n识别候选区域 (网格大小: {grid_size}°)...")
        
        # 不再使用候选区域评分阈值，默认全部评分点参与候选区域识别
        if min_score_threshold is None:
            candidate_data = self.scored_data.copy()
            print(f"候选区域评分阈值: 已关闭，使用全部 {len(candidate_data)} 个评分点")
        else:
            candidate_data = self.scored_data[
                self.scored_data['total_score'] >= min_score_threshold
            ].copy()
            print(
                f"评分阈值筛选后点数: {len(candidate_data)} "
                f"({len(candidate_data)/len(self.scored_data)*100:.1f}%)"
            )
        
        if candidate_data.empty:
            print("警告: 候选区域点集为空")
            self.candidate_clusters = []
            return []
        
        # 网格划分
        lat_min, lat_max = candidate_data['latitude'].min(), candidate_data['latitude'].max()
        lon_min, lon_max = candidate_data['longitude'].min(), candidate_data['longitude'].max()
        
        lat_bins = np.arange(lat_min, lat_max + grid_size, grid_size)
        lon_bins = np.arange(lon_min, lon_max + grid_size, grid_size)
        
        candidate_data['lat_bin'] = pd.cut(
            candidate_data['latitude'], bins=lat_bins, labels=False
        )
        candidate_data['lon_bin'] = pd.cut(
            candidate_data['longitude'], bins=lon_bins, labels=False
        )
        
        # 评估每个网格
        candidate_regions = []
        
        for (lat_idx, lon_idx), group in candidate_data.groupby(['lat_bin', 'lon_bin']):
            if lat_idx is None or lon_idx is None:
                continue
            if len(group) < min_points_per_cell:
                continue
            
            # 评估区域
            region_score = self.cluster_scorer.score_cluster(group)
            if region_score is not None:
                region_score['lat_bin'] = lat_idx
                region_score['lon_bin'] = lon_idx
                region_score['grid_lat_min'] = lat_bins[int(lat_idx)]
                region_score['grid_lat_max'] = lat_bins[int(lat_idx) + 1]
                region_score['grid_lon_min'] = lon_bins[int(lon_idx)]
                region_score['grid_lon_max'] = lon_bins[int(lon_idx) + 1]
                candidate_regions.append(region_score)
        
        # 按得分排序
        candidate_regions.sort(key=lambda x: x['total_score'], reverse=True)
        
        self.candidate_clusters = candidate_regions
        
        print(f"识别出 {len(candidate_regions)} 个候选区域")
        if candidate_regions:
            print(f"最高分区域: {candidate_regions[0]['total_score']:.2f} "
                  f"(风速: {candidate_regions[0]['avg_wind_speed']:.2f} m/s)")
        
        return candidate_regions
    
    def run_nsga2_optimization(
        self,
        use_clusters: bool = True,
        verbose: bool = True
    ) -> List[WindFarmSite]:
        """
        运行NSGA-II优化
        
        Args:
            use_clusters: 是否使用聚类候选点
            verbose: 是否打印详细信息
        
        Returns:
            选中的风电场列表
        """
        if use_clusters and self.candidate_clusters:
            # 使用聚类中心作为候选点
            candidate_df = pd.DataFrame([
                {
                    'latitude': c['center_lat'],
                    'longitude': c['center_lon'],
                    'wind_speed_110m': c['avg_wind_speed'],
                    'distance_to_substation': c['avg_distance'],
                    'nearest_substation': c['nearest_substation'],
                    'total_score': c['total_score']
                }
                for c in self.candidate_clusters
            ])
        else:
            # 使用所有高分点
            candidate_df = self.scorer.get_top_sites(
                self.scored_data, 
                n=500,
                min_spacing_km=2.0
            )
        
        print(f"\n候选点数: {len(candidate_df)}")
        
        # 设置候选点
        self.nsga2.set_candidate_sites(candidate_df)
        
        # 运行优化
        pareto_front, history = self.nsga2.optimize(verbose=verbose)
        
        # 获取最佳方案；一个方案内应同时包含多个互不重叠的风电场
        best_solutions = self.nsga2.get_best_solutions(pareto_front, n=1)
        if not best_solutions:
            self.selected_farms = []
            return []
        best_solution = best_solutions[0]
        
        # 转换为WindFarmSite对象
        selected_farms = []
        for i, site in enumerate(best_solution['sites']):
            
            c_lat = site['latitude']
            c_lon = site['longitude']
            if self.optional_polygon is not None:
                c_lon, c_lat = snap_lon_lat_to_polygon(self.optional_polygon, c_lon, c_lat)
            
            # 计算边界
            min_lat, max_lat, min_lon, max_lon = get_bounding_box(
                c_lat, c_lon,
                self.farm_width, self.farm_height
            )
            
            farm = WindFarmSite(
                id=i + 1,
                center_lat=c_lat,
                center_lon=c_lon,
                min_lat=min_lat,
                max_lat=max_lat,
                min_lon=min_lon,
                max_lon=max_lon,
                avg_wind_speed=site['wind_speed_110m'],
                avg_distance=site['distance_to_substation'],
                nearest_substation=site['nearest_substation'],
                total_score=site.get('total_score', best_solution['weighted_score']),
                point_count=0  # 待计算
            )
            
            selected_farms.append(farm)
        
        self.selected_farms = selected_farms
        return selected_farms
    
    def simple_selection(
        self,
        min_farm_spacing_km: float = 10.0,
        verbose: bool = True
    ) -> List[WindFarmSite]:
        """
        简化选址方法 (贪心算法)
        
        适用于候选区域较少或需要快速结果的情况
        
        算法:
        ─────────────────────────────────────────────────────────
        1. 按综合评分排序
        2. 选择得分最高的区域作为第一个风电场
        3. 依次选择与已选风电场距离≥阈值的最高分区域
        4. 直到选够N个风电场
        ─────────────────────────────────────────────────────────
        
        Args:
            min_farm_spacing_km: 风电场间最小间距 (km)
            verbose: 是否打印详细信息
        
        Returns:
            选中的风电场列表
        """
        if self.scored_data is None:
            self.score_all_sites()
        
        if self.candidate_clusters is None:
            self.identify_candidate_regions()
        
        if verbose:
            print(f"\n使用贪心算法进行简化选址...")
            print(f"风电场间最小间距: {min_farm_spacing_km} km")
        
        selected_farms = []
        selected_coords = []
        
        for cluster in self.candidate_clusters:
            if len(selected_farms) >= self.num_farms:
                break
            
            center_lat = cluster['center_lat']
            center_lon = cluster['center_lon']
            if self.optional_polygon is not None:
                center_lon, center_lat = snap_lon_lat_to_polygon(
                    self.optional_polygon, center_lon, center_lat
                )
            
            # 检查与已选风电场的间距
            is_valid = True
            for s_lat, s_lon in selected_coords:
                dist = haversine_distance(center_lat, center_lon, s_lat, s_lon)
                if dist < min_farm_spacing_km:
                    is_valid = False
                    break
            
            if is_valid:
                # 计算边界
                min_lat, max_lat, min_lon, max_lon = get_bounding_box(
                    center_lat, center_lon,
                    self.farm_width, self.farm_height
                )
                
                farm = WindFarmSite(
                    id=len(selected_farms) + 1,
                    center_lat=center_lat,
                    center_lon=center_lon,
                    min_lat=min_lat,
                    max_lat=max_lat,
                    min_lon=min_lon,
                    max_lon=max_lon,
                    avg_wind_speed=cluster['avg_wind_speed'],
                    avg_distance=cluster['avg_distance'],
                    nearest_substation=cluster['nearest_substation'],
                    total_score=cluster['total_score'],
                    point_count=cluster['point_count']
                )
                
                selected_farms.append(farm)
                selected_coords.append((center_lat, center_lon))
                
                if verbose:
                    print(f"\n选中风电场 {farm.id}:")
                    print(f"  中心坐标: ({farm.center_lat:.5f}, {farm.center_lon:.5f})")
                    print(f"  平均风速: {farm.avg_wind_speed:.2f} m/s")
                    print(f"  最近接入站: {farm.nearest_substation} ({farm.avg_distance:.2f} km)")
                    print(f"  综合得分: {farm.total_score:.2f}")
        
        if len(selected_farms) < self.num_farms:
            print(f"\n警告: 只找到 {len(selected_farms)} 个符合条件的风电场位置")
        
        self.selected_farms = selected_farms
        return selected_farms
    
    def optimize(
        self,
        method: str = 'simple',
        verbose: bool = True
    ) -> List[WindFarmSite]:
        """
        执行选址优化
        
        Args:
            method: 优化方法
                - 'simple': 贪心算法 (快速)
                - 'nsga2': NSGA-II多目标优化 (完整)
            verbose: 是否打印详细信息
        
        Returns:
            选中的风电场列表
        """
        if self.data is None:
            raise ValueError("请先加载数据 (load_data)")
        
        # 评分
        self.score_all_sites()
        
        # 识别候选区域
        self.identify_candidate_regions()
        
        # 选址
        if method == 'simple':
            return self.simple_selection(verbose=verbose)
        elif method == 'nsga2':
            return self.run_nsga2_optimization(verbose=verbose)
        else:
            raise ValueError(f"未知方法: {method}")
    
    def get_farm_data(self, farm: WindFarmSite) -> pd.DataFrame:
        """
        获取风电场区域内的数据点
        
        Args:
            farm: 风电场对象
        
        Returns:
            区域内数据点的DataFrame
        """
        mask = (
            (self.data['latitude'] >= farm.min_lat) &
            (self.data['latitude'] <= farm.max_lat) &
            (self.data['longitude'] >= farm.min_lon) &
            (self.data['longitude'] <= farm.max_lon)
        )
        
        return self.data[mask].copy()
    
    def export_results(self, output_dir: str) -> Dict[str, str]:
        """
        导出结果
        
        Args:
            output_dir: 输出目录
        
        Returns:
            输出文件路径字典
        """
        if self.selected_farms is None:
            raise ValueError("请先运行优化")
        
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        
        files = {}
        
        # 导出风电场汇总
        farms_data = []
        for farm in self.selected_farms:
            farms_data.append({
                'id': farm.id,
                'center_lat': farm.center_lat,
                'center_lon': farm.center_lon,
                'min_lat': farm.min_lat,
                'max_lat': farm.max_lat,
                'min_lon': farm.min_lon,
                'max_lon': farm.max_lon,
                'avg_wind_speed': farm.avg_wind_speed,
                'avg_distance': farm.avg_distance,
                'nearest_substation': farm.nearest_substation,
                'total_score': farm.total_score
            })
        
        farms_df = pd.DataFrame(farms_data)
        farms_file = output_path / 'selected_wind_farms.csv'
        farms_df.to_csv(farms_file, index=False)
        files['farms'] = str(farms_file)
        
        # 导出每个风电场的详细数据
        for farm in self.selected_farms:
            farm_data = self.get_farm_data(farm)
            farm_file = output_path / f'farm_{farm.id}_data.csv'
            farm_data.to_csv(farm_file, index=False)
            files[f'farm_{farm.id}'] = str(farm_file)
        
        print(f"\n结果已导出至: {output_dir}")
        return files
    
    def print_summary(self):
        """打印选址结果摘要"""
        if self.selected_farms is None:
            print("尚未完成选址优化")
            return
        
        print("\n" + "=" * 70)
        print("风电场选址结果摘要")
        print("=" * 70)
        
        for farm in self.selected_farms:
            print(f"\n风电场 {farm.id}:")
            print(f"  中心坐标: ({farm.center_lat:.5f}°N, {farm.center_lon:.5f}°E)")
            print(f"  边界范围:")
            print(f"    纬度: {farm.min_lat:.5f}° ~ {farm.max_lat:.5f}°")
            print(f"    经度: {farm.min_lon:.5f}° ~ {farm.max_lon:.5f}°")
            print(f"  平均风速: {farm.avg_wind_speed:.2f} m/s (110m高度)")
            print(f"  最近接入站: {farm.nearest_substation} (距离: {farm.avg_distance:.2f} km)")
            print(f"  综合得分: {farm.total_score:.2f}")
        
        print("\n" + "=" * 70)
        
        # 统计信息
        total_wind = sum(f.avg_wind_speed for f in self.selected_farms) / len(self.selected_farms)
        total_dist = sum(f.avg_distance for f in self.selected_farms) / len(self.selected_farms)
        
        print(f"整体统计:")
        print(f"  选中风电场数: {len(self.selected_farms)}")
        print(f"  平均风速: {total_wind:.2f} m/s")
        print(f"  平均接入距离: {total_dist:.2f} km")
        print("=" * 70)


if __name__ == "__main__":
    # 测试选址优化
    print("风电场选址优化测试")
    
    # 创建模拟数据
    np.random.seed(42)
    n_sites = 1000
    
    test_data = pd.DataFrame({
        'latitude': np.random.uniform(36.0, 37.0, n_sites),
        'longitude': np.random.uniform(112.0, 113.5, n_sites),
        'wind_speed_110m': np.random.uniform(4.5, 9.5, n_sites),
        'distance_to_substation': np.random.uniform(3.0, 60.0, n_sites),
        'nearest_substation': np.random.choice(
            ['兴盛', '沁州', '侯堡', '东鸣', '长治西', '潞城', '大堡头'], 
            n_sites
        )
    })
    
    # 初始化优化器
    optimizer = SiteSelectionOptimizer(
        num_farms=3,
        farm_width=4000,
        farm_height=4000
    )
    
    # 加载数据
    optimizer.load_data(test_data)
    
    # 运行优化
    selected_farms = optimizer.optimize(method='simple', verbose=True)
    
    # 打印结果
    optimizer.print_summary()
