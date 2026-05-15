"""
可选开发区域（GeoJSON 多边形）约束工具
Coordinates: GeoJSON 与 shapely 均为 x=经度, y=纬度
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional, Union

import numpy as np
import pandas as pd
from shapely import contains_xy
from shapely.geometry import Point, shape
from shapely.ops import unary_union


def load_optional_area_polygon(geojson_path: Union[str, Path]) -> Any:
    """
    从 GeoJSON 文件加载单一多边形（或合并多个面）。
    """
    path = Path(geojson_path)
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)

    geoms = []
    if data.get("type") == "FeatureCollection":
        for feat in data.get("features", []):
            g = feat.get("geometry")
            if g:
                geoms.append(shape(g))
    elif data.get("type") == "Feature":
        geoms.append(shape(data["geometry"]))
    else:
        geoms.append(shape(data))

    if not geoms:
        raise ValueError(f"GeoJSON 中无几何: {path}")

    merged = unary_union(geoms)
    if merged.is_empty:
        raise ValueError(f"合并后几何为空: {path}")
    if merged.geom_type not in ("Polygon", "MultiPolygon"):
        raise ValueError(f"期望 Polygon/MultiPolygon，得到: {merged.geom_type}")

    return merged


def filter_dataframe_in_polygon(
    df: pd.DataFrame,
    polygon: Any,
    lat_col: str = "latitude",
    lon_col: str = "longitude",
) -> pd.DataFrame:
    """仅保留落在多边形内的点（经纬度列）。"""
    if df.empty:
        return df.copy()

    lon = df[lon_col].to_numpy(dtype=np.float64)
    lat = df[lat_col].to_numpy(dtype=np.float64)

    mask = contains_xy(polygon, lon, lat)

    return df.loc[mask].copy()


def snap_lon_lat_to_polygon(polygon: Any, lon: float, lat: float) -> tuple[float, float]:
    """
    若点不在多边形内，沿与 representative_point 的连线二分，落到边界内侧附近。
    """
    p = Point(float(lon), float(lat))
    if polygon.contains(p):
        return lon, lat

    inside = polygon.representative_point()
    ix, iy = float(inside.x), float(inside.y)
    px, py = float(p.x), float(p.y)

    lo, hi = 0.0, 1.0
    for _ in range(48):
        t = (lo + hi) / 2.0
        mx = px + t * (ix - px)
        my = py + t * (iy - py)
        if polygon.contains(Point(mx, my)):
            hi = t
        else:
            lo = t

    t = hi
    mx = px + t * (ix - px)
    my = py + t * (iy - py)
    return mx, my
