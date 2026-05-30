// 沁水县接入站、地图范围与实验参数
// 与 config/params.py 中 QINGSHUI_SUBSTATIONS 对齐
import qinshuiRegionGeoJSON from './qinshui-region.json'

// 沁水县区域和可用区域都使用 qinshui.geojson
export const changzhiGeoJSON = qinshuiRegionGeoJSON
export const editedGeoJSON = qinshuiRegionGeoJSON

export const substations = [
  { name: '沁水北变电站', latitude: 35.95, longitude: 112.35 },
  { name: '沁水中变电站', latitude: 35.72, longitude: 112.40 },
  { name: '沁河南变电站', latitude: 35.53, longitude: 112.38 }
]

/** 沁水县初始 fitBounds（基于风速数据范围：纬度35.39~36.06，经度111.94~112.78） */
export const mapBounds = {
  min_lat: 35.3,
  max_lat: 36.15,
  min_lon: 111.85,
  max_lon: 112.9
}

/** 沁水县实验参数 */
export const experimentParams = {
  project: {
    name: '沁水县风电场选址与布局优化',
    num_farms: 3,
    turbines_per_farm: 8,
    total_turbines: 24,
    data_source: 'qinshui-wind-speed_100m.csv（100m 栅格）'
  },
  turbine: {
    model_used: 'EN-200/5.0',
    model_alternative: 'EN-200/6.25',
    rotor_diameter: 200,
    hub_height: 110,
    rated_power_5mw: 5000,
    rated_power_6mw: 6250,
    cut_in_speed: 3.0,
    cut_out_speed: 25.0,
    rated_speed_5mw: 10.2,
    rated_speed_6mw: 11.0,
    cost_5mw: 1300,
    cost_6mw: 1300,
    foundation_cost: 50,
    grid_cost_per_km: 30
  },
  wind: {
    data_height: 100,
    target_height: 110,
    shear_exponent: 0.143,
    correction_factor: 1.0136,
    air_density: 1.225,
    data_wind_range: '栅格原始值（100m）',
    corrected_wind_range: '换算至轮毂高度 110m'
  },
  algorithm: {
    site_selection: '改进 NSGA-II',
    layout_optimization: '改进 GA-PSO',
    grid_size: '0.05°',
    min_farm_distance: 10
  },
  constraints: {
    min_spacing: 1000,
    farm_size: '4 km × 4 km（约 16 km²）',
    min_wind_speed: 3.0,
    max_wind_speed: 25.0,
    boundary: '无（全部区域可用）'
  },
  economic: {
    discount_rate: 0.08,
    project_lifetime: 20,
    annual_om_ratio: 0.02
  }
}
