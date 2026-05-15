"""
数据预处理模块
Data Preprocessing Module

功能:
1. 读取风速数据
2. 高度换算 (100m -> 110m)
3. 计算风功率密度
4. 计算到最近接入站距离
5. 数据质量检查和清洗
"""

import numpy as np
import pandas as pd
from typing import Tuple, List, Optional
from pathlib import Path

import sys
sys.path.append(str(Path(__file__).parent.parent))

from config.params import (
    WIND_RESOURCE, SUBSTATIONS, SITE_CONSTRAINTS,
    TURBINE_5MW, TURBINE_6MW
)
from src.utils.geo_utils import batch_distance_to_substations
from src.utils.wind_utils import (
    wind_speed_height_correction, 
    wind_power_density,
    turbine_power_output
)


class WindDataPreprocessor:
    """风速数据预处理器"""
    
    def __init__(
        self,
        ref_height: float = 100.0,
        target_height: float = 110.0,
        shear_exponent: float = 0.143,
        substations: Optional[List] = None,
    ):
        """
        初始化预处理器
        
        Args:
            ref_height: 参考高度 (m)
            target_height: 目标高度 (m)
            shear_exponent: 风切变指数
            substations: 接入站列表（SubstationInfo 对象列表）；为 None 时使用全局 SUBSTATIONS
        """
        self.ref_height = ref_height
        self.target_height = target_height
        self.shear_exponent = shear_exponent
        
        # 预计算高度换算系数
        self.height_correction = (target_height / ref_height) ** shear_exponent
        
        # 接入站数据
        _substations = substations if substations is not None else SUBSTATIONS
        self.substations = [
            (s.name, s.latitude, s.longitude) for s in _substations
        ]
    
    def load_wind_data(self, filepath: str) -> pd.DataFrame:
        """
        读取风速数据文件
        
        预期CSV格式:
        - latitude: 纬度
        - longitude: 经度
        - wind_speed: 风速 (m/s) 或其他列名
        
        Args:
            filepath: CSV文件路径
        
        Returns:
            DataFrame包含纬度、经度、风速
        """
        print(f"正在读取数据文件: {filepath}")
        df = pd.read_csv(filepath)
        
        # 标准化列名
        column_mapping = {
            'lat': 'latitude',
            'lon': 'longitude',
            'lng': 'longitude',
            'x': 'longitude',
            'y': 'latitude',
            'wind_speed': 'wind_speed_100m',
            'windspeed': 'wind_speed_100m',
            'ws': 'wind_speed_100m',
            'value': 'wind_speed_100m'
        }
        
        df = df.rename(columns={
            k: v for k, v in column_mapping.items() 
            if k in df.columns
        })
        
        print(f"数据加载完成: {len(df)} 条记录")
        print(f"列名: {list(df.columns)}")
        
        return df
    
    def apply_height_correction(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        应用风速高度换算
        
        将100m高度风速换算到110m轮毂高度
        
        公式:
        ─────────────────────────────────────────────────────
        v_110 = v_100 × (110/100)^α = v_100 × 1.0136
        ─────────────────────────────────────────────────────
        
        Args:
            df: 包含wind_speed_100m列的DataFrame
        
        Returns:
            添加wind_speed_110m列的DataFrame
        """
        wind_col = None
        for col in ['wind_speed_100m', 'wind_speed', 'value']:
            if col in df.columns:
                wind_col = col
                break
        
        if wind_col is None:
            raise ValueError("找不到风速列")
        
        df['wind_speed_110m'] = df[wind_col] * self.height_correction
        
        print(f"高度换算完成:")
        print(f"  参考高度: {self.ref_height}m")
        print(f"  目标高度: {self.target_height}m")
        print(f"  换算系数: {self.height_correction:.4f}")
        
        return df
    
    def calculate_wind_power_density(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算风功率密度
        
        公式:
        ─────────────────────────────────────────────────────
        WPD = 0.5 × ρ × v³  (W/m²)
        
        其中 ρ = 1.225 kg/m³ (标准大气压)
        ─────────────────────────────────────────────────────
        
        Args:
            df: 包含wind_speed_110m列的DataFrame
        
        Returns:
            添加wind_power_density列的DataFrame
        """
        df['wind_power_density'] = 0.5 * WIND_RESOURCE.air_density * df['wind_speed_110m'] ** 3
        
        print(f"风功率密度计算完成:")
        print(f"  最小值: {df['wind_power_density'].min():.1f} W/m^2")
        print(f"  最大值: {df['wind_power_density'].max():.1f} W/m^2")
        print(f"  平均值: {df['wind_power_density'].mean():.1f} W/m^2")
        
        return df
    
    def calculate_substation_distances(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算每个点到最近接入站的距离
        
        使用Haversine公式计算大圆距离
        
        Args:
            df: 包含latitude, longitude列的DataFrame
        
        Returns:
            添加distance_to_substation和nearest_substation列的DataFrame
        """
        print("正在计算到接入站距离...")
        
        distances, names = batch_distance_to_substations(
            df['latitude'].values,
            df['longitude'].values,
            self.substations
        )
        
        df['distance_to_substation'] = distances
        df['nearest_substation'] = names
        
        print(f"接入站距离计算完成:")
        print(f"  最小距离: {df['distance_to_substation'].min():.2f} km")
        print(f"  最大距离: {df['distance_to_substation'].max():.2f} km")
        print(f"  平均距离: {df['distance_to_substation'].mean():.2f} km")
        
        return df
    
    def calculate_estimated_power(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        计算估算发电功率
        
        根据风速选择合适的风机型号并计算功率
        
        Args:
            df: 包含wind_speed_110m列的DataFrame
        
        Returns:
            添加estimated_power_5mw和estimated_power_6mw列的DataFrame
        """
        # EN-200/5.0 功率
        df['power_5mw'] = df['wind_speed_110m'].apply(
            lambda v: turbine_power_output(
                v, TURBINE_5MW.rated_power, TURBINE_5MW.rated_speed,
                TURBINE_5MW.cut_in_speed, TURBINE_5MW.cut_out_speed,
                TURBINE_5MW.generator_efficiency
            )
        )
        
        # EN-200/6.25 功率
        df['power_6mw'] = df['wind_speed_110m'].apply(
            lambda v: turbine_power_output(
                v, TURBINE_6MW.rated_power, TURBINE_6MW.rated_speed,
                TURBINE_6MW.cut_in_speed, TURBINE_6MW.cut_out_speed,
                TURBINE_6MW.generator_efficiency
            )
        )
        
        print(f"发电功率估算完成:")
        print(f"  5MW风机平均功率: {df['power_5mw'].mean():.0f} kW")
        print(f"  6MW风机平均功率: {df['power_6mw'].mean():.0f} kW")
        
        return df
    
    def filter_valid_sites(self, df: pd.DataFrame) -> pd.DataFrame:
        """
        过滤有效场址
        
        条件:
        1. 风速 >= 切入风速 (3 m/s)
        2. 风速 <= 切出风速 (25 m/s)
        3. 数据有效 (非空、非异常)
        
        Args:
            df: 原始DataFrame
        
        Returns:
            过滤后的DataFrame
        """
        original_count = len(df)
        
        # 过滤条件
        mask = (
            (df['wind_speed_110m'] >= SITE_CONSTRAINTS.min_wind_speed) &
            (df['wind_speed_110m'] <= SITE_CONSTRAINTS.max_wind_speed) &
            (df['wind_speed_110m'].notna()) &
            (df['latitude'].notna()) &
            (df['longitude'].notna())
        )
        
        df_filtered = df[mask].copy()
        
        print(f"有效场址过滤:")
        print(f"  原始记录数: {original_count}")
        print(f"  有效记录数: {len(df_filtered)}")
        print(f"  过滤比例: {(original_count - len(df_filtered)) / original_count * 100:.1f}%")
        
        return df_filtered
    
    def preprocess(self, filepath: str, output_path: Optional[str] = None) -> pd.DataFrame:
        """
        完整预处理流程
        
        步骤:
        1. 读取数据
        2. 高度换算 (100m -> 110m)
        3. 计算风功率密度
        4. 计算接入站距离
        5. 计算估算功率
        6. 过滤有效场址
        
        Args:
            filepath: 输入CSV文件路径
            output_path: 输出CSV文件路径 (可选)
        
        Returns:
            预处理后的DataFrame
        """
        print("=" * 60)
        print("开始数据预处理")
        print("=" * 60)
        
        # 1. 读取数据
        df = self.load_wind_data(filepath)
        
        # 2. 高度换算
        df = self.apply_height_correction(df)
        
        # 3. 计算风功率密度
        df = self.calculate_wind_power_density(df)
        
        # 4. 计算接入站距离
        df = self.calculate_substation_distances(df)
        
        # 5. 计算估算功率
        df = self.calculate_estimated_power(df)
        
        # 6. 过滤有效场址
        df = self.filter_valid_sites(df)
        
        # 保存结果
        if output_path:
            df.to_csv(output_path, index=False)
            print(f"\n预处理结果已保存至: {output_path}")
        
        print("=" * 60)
        print("数据预处理完成")
        print("=" * 60)
        
        return df
    
    def get_statistics(self, df: pd.DataFrame) -> dict:
        """
        获取数据统计信息
        
        Args:
            df: 预处理后的DataFrame
        
        Returns:
            统计信息字典
        """
        stats = {
            'total_points': len(df),
            'wind_speed_110m': {
                'min': df['wind_speed_110m'].min(),
                'max': df['wind_speed_110m'].max(),
                'mean': df['wind_speed_110m'].mean(),
                'std': df['wind_speed_110m'].std()
            },
            'wind_power_density': {
                'min': df['wind_power_density'].min(),
                'max': df['wind_power_density'].max(),
                'mean': df['wind_power_density'].mean()
            },
            'distance_to_substation': {
                'min': df['distance_to_substation'].min(),
                'max': df['distance_to_substation'].max(),
                'mean': df['distance_to_substation'].mean()
            },
            'lat_range': (df['latitude'].min(), df['latitude'].max()),
            'lon_range': (df['longitude'].min(), df['longitude'].max()),
            'nearest_substation_counts': df['nearest_substation'].value_counts().to_dict()
        }
        
        return stats


if __name__ == "__main__":
    # 测试预处理
    preprocessor = WindDataPreprocessor()
    
    # 使用实际数据文件路径
    data_path = Path(__file__).parent.parent.parent / "edited_wind-speed_100m.csv"
    
    if data_path.exists():
        df = preprocessor.preprocess(
            str(data_path),
            str(data_path.parent / "wind_farm_optimization" / "data" / "preprocessed_wind_data.csv")
        )
        
        # 打印统计信息
        stats = preprocessor.get_statistics(df)
        print("\n数据统计:")
        for key, value in stats.items():
            print(f"  {key}: {value}")
    else:
        print(f"数据文件不存在: {data_path}")
