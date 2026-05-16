// 接入站、长治边界 GeoJSON、地图范围与实验参数（与 config/params.py 及根目录 GeoJSON 对齐）
import changzhiGeoJSON from './changzhi-boundary.json'
import editedGeoJSON from './changzhi-edited.json'

export { changzhiGeoJSON, editedGeoJSON }

export const substations = [
  { name: '兴盛', latitude: 36.58406, longitude: 112.20197 },
  { name: '沁州', latitude: 36.75887, longitude: 112.70548 },
  { name: '侯堡', latitude: 36.43694, longitude: 112.97835 },
  { name: '东鸣', latitude: 36.2613, longitude: 112.89804 },
  { name: '长治西', latitude: 36.25609, longitude: 113.07151 },
  { name: '潞城', latitude: 36.44854, longitude: 113.20881 },
  { name: '大堡头', latitude: 36.05872, longitude: 112.93697 }
]

/** 初始 fitBounds（长治市外接矩形，略扩边） */
export const mapBounds = {
  min_lat: 35.8,
  max_lat: 37.15,
  min_lon: 111.95,
  max_lon: 113.75
}

/** 与 TablePage 展示字段一致；风电场数量等与当前 generatedData.js 同步时可再覆盖 */
export const experimentParams = {
  project: {
    name: '长治地区风电场选址与布局优化',
    num_farms: 2,
    turbines_per_farm: 8,
    total_turbines: 16,
    data_source: 'changzhi_edited_wind-speed_100m.tif（100m 栅格）'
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
    cost_5mw: 3000,
    cost_6mw: 3750,
    foundation_cost: 50,
    grid_cost_per_km: 80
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
    boundary: 'changzhi-edited.geojson'
  },
  economic: {
    discount_rate: 0.08,
    project_lifetime: 20,
    annual_om_ratio: 0.02
  }
}
