"""
地理计算工具函数
Geographic Calculation Utilities
"""

import numpy as np
from typing import List, Tuple, Optional
from dataclasses import dataclass


@dataclass
class Point:
    """地理点坐标"""
    latitude: float   # 纬度
    longitude: float  # 经度
    
    def __iter__(self):
        return iter((self.latitude, self.longitude))
    
    def to_tuple(self) -> Tuple[float, float]:
        return (self.latitude, self.longitude)


def haversine_distance(
    lat1: float, lon1: float, 
    lat2: float, lon2: float,
    earth_radius: float = 6371.0
) -> float:
    """
    使用Haversine公式计算两点间的大圆距离
    
    Haversine Formula:
    ─────────────────────────────────────────────────────────
    a = sin²(Δφ/2) + cos(φ₁) × cos(φ₂) × sin²(Δλ/2)
    c = 2 × arctan2(√a, √(1-a))
    d = R × c
    ─────────────────────────────────────────────────────────
    
    Args:
        lat1, lon1: 第一个点的纬度、经度 (度)
        lat2, lon2: 第二个点的纬度、经度 (度)
        earth_radius: 地球半径 (km), 默认6371km
    
    Returns:
        两点间的距离 (km)
    """
    # 转换为弧度
    lat1_rad = np.radians(lat1)
    lat2_rad = np.radians(lat2)
    delta_lat = np.radians(lat2 - lat1)
    delta_lon = np.radians(lon2 - lon1)
    
    # Haversine公式
    a = (np.sin(delta_lat / 2) ** 2 + 
         np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(delta_lon / 2) ** 2)
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
    
    return earth_radius * c


def euclidean_distance(
    x1: float, y1: float, 
    x2: float, y2: float
) -> float:
    """
    计算欧几里得距离
    
    Formula:
    ─────────────────────────────────────────────────────────
    d = √[(x₂-x₁)² + (y₂-y₁)²]
    ─────────────────────────────────────────────────────────
    
    Args:
        x1, y1: 第一个点坐标
        x2, y2: 第二个点坐标
    
    Returns:
        两点间的欧几里得距离
    """
    return np.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def distance_to_nearest_substation(
    lat: float, lon: float, 
    substations: List[Tuple[str, float, float]]
) -> Tuple[float, str]:
    """
    计算点到最近接入站的距离
    
    Args:
        lat, lon: 点的纬度、经度
        substations: 接入站列表 [(名称, 纬度, 经度), ...]
    
    Returns:
        (最近距离km, 最近接入站名称)
    """
    min_distance = float('inf')
    nearest_name = ""
    
    for name, sub_lat, sub_lon in substations:
        dist = haversine_distance(lat, lon, sub_lat, sub_lon)
        if dist < min_distance:
            min_distance = dist
            nearest_name = name
    
    return min_distance, nearest_name


def batch_distance_to_substations(
    lats: np.ndarray, 
    lons: np.ndarray, 
    substations: List[Tuple[str, float, float]]
) -> Tuple[np.ndarray, List[str]]:
    """
    批量计算多个点到最近接入站的距离
    
    Args:
        lats: 纬度数组
        lons: 经度数组
        substations: 接入站列表
    
    Returns:
        (距离数组, 最近接入站名称列表)
    """
    n = len(lats)
    distances = np.full(n, np.inf)
    nearest_names = [""] * n
    
    for name, sub_lat, sub_lon in substations:
        # 向量化计算到该接入站的距离
        lat_rad = np.radians(lats)
        sub_lat_rad = np.radians(sub_lat)
        delta_lat = np.radians(lats - sub_lat)
        delta_lon = np.radians(lons - sub_lon)
        
        a = (np.sin(delta_lat / 2) ** 2 + 
             np.cos(lat_rad) * np.cos(sub_lat_rad) * np.sin(delta_lon / 2) ** 2)
        c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
        dist = 6371.0 * c
        
        # 更新最近距离
        mask = dist < distances
        distances[mask] = dist[mask]
        for i in np.where(mask)[0]:
            nearest_names[i] = name
    
    return distances, nearest_names


def degrees_to_meters(
    lat: float, 
    delta_lat: float = 0.0, 
    delta_lon: float = 0.0
) -> Tuple[float, float]:
    """
    将经纬度差值转换为米
    
    Formula:
    ─────────────────────────────────────────────────────────
    Δy (南北方向) = Δlat × 111,320 m
    Δx (东西方向) = Δlon × 111,320 × cos(lat) m
    ─────────────────────────────────────────────────────────
    
    Args:
        lat: 纬度 (度)
        delta_lat: 纬度差值 (度)
        delta_lon: 经度差值 (度)
    
    Returns:
        (东西方向距离m, 南北方向距离m)
    """
    meters_per_degree = 111320.0  # 每度约111.32km
    
    # 南北方向 (纬度)
    dy = delta_lat * meters_per_degree
    
    # 东西方向 (经度) - 需要乘以cos(lat)
    dx = delta_lon * meters_per_degree * np.cos(np.radians(lat))
    
    return dx, dy


def meters_to_degrees(
    lat: float, 
    dx: float = 0.0, 
    dy: float = 0.0
) -> Tuple[float, float]:
    """
    将米转换为经纬度差值
    
    Args:
        lat: 纬度 (度)
        dx: 东西方向距离 (m)
        dy: 南北方向距离 (m)
    
    Returns:
        (经度差值度, 纬度差值度)
    """
    meters_per_degree = 111320.0
    
    # 纬度差值
    delta_lat = dy / meters_per_degree
    
    # 经度差值 (需要除以cos(lat))
    delta_lon = dx / (meters_per_degree * np.cos(np.radians(lat)))
    
    return delta_lon, delta_lat


def get_bounding_box(
    center_lat: float, 
    center_lon: float, 
    width_m: float, 
    height_m: float
) -> Tuple[float, float, float, float]:
    """
    根据中心点和尺寸获取边界框
    
    Args:
        center_lat, center_lon: 中心点坐标
        width_m: 宽度 (m)
        height_m: 高度 (m)
    
    Returns:
        (min_lat, max_lat, min_lon, max_lon)
    """
    delta_lon, delta_lat = meters_to_degrees(center_lat, width_m / 2, height_m / 2)
    
    return (
        center_lat - delta_lat,  # min_lat
        center_lat + delta_lat,  # max_lat
        center_lon - delta_lon,  # min_lon
        center_lon + delta_lon   # max_lon
    )


def point_in_rectangle(
    lat: float, lon: float,
    min_lat: float, max_lat: float,
    min_lon: float, max_lon: float
) -> bool:
    """
    判断点是否在矩形区域内
    
    Args:
        lat, lon: 点坐标
        min_lat, max_lat, min_lon, max_lon: 边界框
    
    Returns:
        是否在区域内
    """
    return (min_lat <= lat <= max_lat) and (min_lon <= lon <= max_lon)


def calculate_grid_resolution(
    min_lat: float, max_lat: float,
    min_lon: float, max_lon: float,
    target_resolution_m: float = 100.0
) -> Tuple[int, int, float, float]:
    """
    计算网格分辨率
    
    Args:
        min_lat, max_lat, min_lon, max_lon: 边界框
        target_resolution_m: 目标分辨率 (m)
    
    Returns:
        (行数, 列数, 纬度步长, 经度步长)
    """
    center_lat = (min_lat + max_lat) / 2
    
    # 计算区域尺寸
    width_deg = max_lon - min_lon
    height_deg = max_lat - min_lat
    
    dx, dy = degrees_to_meters(center_lat, height_deg, width_deg)
    
    # 计算网格数量
    n_rows = max(1, int(np.abs(dy) / target_resolution_m))
    n_cols = max(1, int(np.abs(dx) / target_resolution_m))
    
    # 计算步长
    lat_step = height_deg / n_rows
    lon_step = width_deg / n_cols
    
    return n_rows, n_cols, lat_step, lon_step


if __name__ == "__main__":
    # 测试距离计算
    # 兴盛站到沁州站的距离
    dist = haversine_distance(36.58406, 112.20197, 36.75887, 112.70548)
    print(f"兴盛站到沁州站距离: {dist:.2f} km")
    
    # 测试度到米的转换
    dx, dy = degrees_to_meters(36.5, 0.1, 0.1)
    print(f"0.1度 = 东西方向 {dx:.0f}m, 南北方向 {dy:.0f}m")
