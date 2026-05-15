"""
工具函数模块
包含通用的计算函数
"""

import numpy as np
from typing import Tuple, List

# ============== 常量定义 ==============

# 风切变参数
WIND_SHEAR_EXPONENT = 0.143  # 风切变指数 (1/7)
REF_HEIGHT = 100  # 参考高度 (m)
HUB_HEIGHT = 110  # 轮毂高度 (m)
HEIGHT_CORRECTION = (HUB_HEIGHT / REF_HEIGHT) ** WIND_SHEAR_EXPONENT  # 约1.0136

# 地理常量
KM_PER_DEGREE = 111  # 每度经纬度约111公里

# 风机参数
ROTOR_DIAMETER = 200  # 风轮直径 (m)
ROTOR_RADIUS = 100  # 叶片半径 (m)
MIN_SPACING = 1000  # 最小间距 (m) = 5D

# 尾流模型参数
WAKE_DECAY_COEF = 0.075  # 尾流衰减系数
THRUST_COEF = 0.8  # 推力系数


def wind_speed_at_hub_height(v_100: float) -> float:
    """
    将100m高度风速换算到110m轮毂高度
    
    公式: v_110 = v_100 × (110/100)^α
    
    参数:
        v_100: 100m高度风速 (m/s)
    
    返回:
        110m高度风速 (m/s)
    """
    return v_100 * HEIGHT_CORRECTION


def haversine_distance(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """
    计算两点间的球面距离（Haversine公式）
    
    参数:
        lon1, lat1: 第一点经纬度 (度)
        lon2, lat2: 第二点经纬度 (度)
    
    返回:
        距离 (km)
    """
    R = 6371  # 地球半径 (km)
    
    lat1_rad = np.radians(lat1)
    lat2_rad = np.radians(lat2)
    dlat = np.radians(lat2 - lat1)
    dlon = np.radians(lon2 - lon1)
    
    a = np.sin(dlat/2)**2 + np.cos(lat1_rad) * np.cos(lat2_rad) * np.sin(dlon/2)**2
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1-a))
    
    return R * c


def simple_distance(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    """
    简化的距离计算（适用于小范围）
    
    参数:
        lon1, lat1: 第一点经纬度 (度)
        lon2, lat2: 第二点经纬度 (度)
    
    返回:
        距离 (km)
    """
    # 经度方向需要考虑纬度修正
    avg_lat = (lat1 + lat2) / 2
    lon_scale = np.cos(np.radians(avg_lat))
    
    dx = (lon2 - lon1) * KM_PER_DEGREE * lon_scale
    dy = (lat2 - lat1) * KM_PER_DEGREE
    
    return np.sqrt(dx**2 + dy**2)


def latlon_to_meters(lon: float, lat: float, ref_lon: float, ref_lat: float) -> Tuple[float, float]:
    """
    将经纬度转换为以参考点为原点的米坐标
    
    参数:
        lon, lat: 目标点经纬度
        ref_lon, ref_lat: 参考点经纬度
    
    返回:
        (x, y) 米坐标
    """
    lon_scale = np.cos(np.radians(ref_lat))
    x = (lon - ref_lon) * KM_PER_DEGREE * 1000 * lon_scale
    y = (lat - ref_lat) * KM_PER_DEGREE * 1000
    return x, y


def meters_to_latlon(x: float, y: float, ref_lon: float, ref_lat: float) -> Tuple[float, float]:
    """
    将米坐标转换为经纬度
    
    参数:
        x, y: 米坐标
        ref_lon, ref_lat: 参考点经纬度
    
    返回:
        (lon, lat) 经纬度
    """
    lon_scale = np.cos(np.radians(ref_lat))
    lon = ref_lon + x / (KM_PER_DEGREE * 1000 * lon_scale)
    lat = ref_lat + y / (KM_PER_DEGREE * 1000)
    return lon, lat


def wind_score(v: float) -> float:
    """
    风速评分函数
    
    参数:
        v: 风速 (m/s)
    
    返回:
        评分 (3-10)
    """
    if v >= 9.0:
        return 10
    elif v >= 8.5:
        return 9
    elif v >= 8.0:
        return 8
    elif v >= 7.5:
        return 7
    elif v >= 7.0:
        return 6
    elif v >= 6.5:
        return 5
    elif v >= 6.0:
        return 4
    else:
        return 3


def distance_score(d: float) -> float:
    """
    接入站距离评分函数
    
    参数:
        d: 到最近接入站的距离 (km)
    
    返回:
        评分 (4-10)
    """
    if d < 5:
        return 10
    elif d < 10:
        return 9
    elif d < 15:
        return 8
    elif d < 20:
        return 7
    elif d < 30:
        return 6
    elif d < 40:
        return 5
    else:
        return 4


def calculate_composite_score(wind_speed: float, distance: float, 
                              w_wind: float = 0.6, w_dist: float = 0.4) -> float:
    """
    计算综合评分
    
    公式: S = w1 × S_wind + w2 × S_dist
    
    参数:
        wind_speed: 风速 (m/s)
        distance: 到接入站距离 (km)
        w_wind: 风速权重 (默认0.6)
        w_dist: 距离权重 (默认0.4)
    
    返回:
        综合评分
    """
    s_wind = wind_score(wind_speed)
    s_dist = distance_score(distance)
    return w_wind * s_wind + w_dist * s_dist
