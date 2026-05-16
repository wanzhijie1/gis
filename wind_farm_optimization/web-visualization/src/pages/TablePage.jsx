import React, { useMemo } from 'react'
import { Table, Descriptions, Statistic, Row, Col, Tabs } from 'antd'
import { substations, experimentParams, getStatistics } from '../data'
import { useUserScenario } from '../context/UserScenarioContext'
import '../styles/table.scss'

function TablePage() {
  const { farms, turbines, isCustom, meta } = useUserScenario()
  const stats = getStatistics(farms, turbines)

  const projectParams = useMemo(() => {
    const totalTurbines = Object.values(turbines).flat().length
    const avgPerFarm = farms.length ? Math.round(totalTurbines / farms.length) : 0
    const base = { ...experimentParams.project }
    if (isCustom && meta) {
      const extra = meta.rowCount != null ? `（${meta.rowCount} 点）` : ''
      return {
        ...base,
        num_farms: farms.length,
        turbines_per_farm: meta.turbinesPerFarm,
        total_turbines: totalTurbines,
        data_source: `用户上传并经 Python 优化：${meta.fileName}${extra}`
      }
    }
    return {
      ...base,
      num_farms: farms.length,
      turbines_per_farm: avgPerFarm,
      total_turbines: totalTurbines
    }
  }, [farms, turbines, isCustom, meta])

  // 风电场表格列
  const farmColumns = [
    { title: '风电场', dataIndex: 'id', key: 'id', render: v => `风电场 ${v}` },
    { title: '中心纬度', dataIndex: 'center_lat', key: 'lat', render: v => v.toFixed(5) + '°' },
    { title: '中心经度', dataIndex: 'center_lon', key: 'lon', render: v => v.toFixed(5) + '°' },
    { title: '风机型号', dataIndex: 'turbine_model', key: 'model' },
    { title: '单台成本(万)', dataIndex: 'turbine_cost_per_unit', key: 'cost' },
    { title: '平均风速(m/s)', dataIndex: 'avg_wind_speed', key: 'wind', render: v => v.toFixed(2) },
    { title: '年发电量(GWh)', dataIndex: 'annual_energy_gwh', key: 'aep', render: v => v.toFixed(2) },
    { title: '度电成本(元/kWh)', dataIndex: 'lcoe', key: 'lcoe', render: v => v.toFixed(4) },
    { title: '最近接入站', dataIndex: 'nearest_substation', key: 'sub' },
    { title: '接入距离(km)', dataIndex: 'distance_to_substation', key: 'dist', render: v => v.toFixed(2) },
  ]

  // 风机表格列
  const turbineColumns = [
    { title: '风电场', dataIndex: 'farmId', key: 'farm', render: v => `风电场 ${v}` },
    { title: '风机编号', dataIndex: 'id', key: 'id' },
    { title: '型号', dataIndex: 'turbine_model', key: 'model' },
    { title: '纬度', dataIndex: 'latitude', key: 'lat', render: v => v.toFixed(5) + '°' },
    { title: '经度', dataIndex: 'longitude', key: 'lon', render: v => v.toFixed(5) + '°' },
  ]

  // 整合风机数据
  const allTurbines = []
  Object.entries(turbines).forEach(([farmId, list]) => {
    list.forEach(t => {
      allTurbines.push({ ...t, farmId: parseInt(farmId), key: `${farmId}-${t.id}` })
    })
  })

  // 接入站表格列
  const substationColumns = [
    { title: '接入站名称', dataIndex: 'name', key: 'name' },
    { title: '纬度', dataIndex: 'latitude', key: 'lat', render: v => v.toFixed(5) + '°' },
    { title: '经度', dataIndex: 'longitude', key: 'lon', render: v => v.toFixed(5) + '°' },
  ]

  const tabItems = [
    {
      key: 'summary',
      label: '结果汇总',
      children: (
        <>
          <Row gutter={16} style={{ marginBottom: 20 }}>
            <Col span={6}><Statistic title="年发电量" value={stats.totalAEP} suffix="GWh" /></Col>
            <Col span={6}><Statistic title="风机数量" value={stats.totalTurbines} suffix="台" /></Col>
            <Col span={6}><Statistic title="平均风速" value={stats.avgWindSpeed} suffix="m/s" /></Col>
            <Col span={6}><Statistic title="度电成本" value={stats.avgLCOE} suffix="元/kWh" /></Col>
          </Row>
          <div className="section">
            <div className="section__title">风电场汇总</div>
            <Table columns={farmColumns} dataSource={farms.map(f => ({...f, key: f.id}))} pagination={false} size="small" scroll={{ x: 1200 }} />
          </div>
        </>
      )
    },
    {
      key: 'turbines',
      label: '风机坐标',
      children: (
          <div className="section">
            <div className="section__title">{stats.totalTurbines} 台风机详细坐标</div>
          <Table columns={turbineColumns} dataSource={allTurbines} pagination={false} size="small" />
        </div>
      )
    },
    {
      key: 'substations',
      label: '接入站',
      children: (
        <div className="section">
          <div className="section__title">电网接入站位置</div>
          <Table columns={substationColumns} dataSource={substations.map((s,i) => ({...s, key: i}))} pagination={false} size="small" />
        </div>
      )
    },
    {
      key: 'params',
      label: '实验参数',
      children: (
        <>
          <div className="param-group">
            <div className="param-group__title">项目参数</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="项目名称">{projectParams.name}</Descriptions.Item>
              <Descriptions.Item label="风电场数量">{projectParams.num_farms} 个</Descriptions.Item>
              <Descriptions.Item label="单场风机数">{projectParams.turbines_per_farm} 台</Descriptions.Item>
              <Descriptions.Item label="风机总数">{projectParams.total_turbines} 台</Descriptions.Item>
              <Descriptions.Item label="数据来源">{projectParams.data_source}</Descriptions.Item>
            </Descriptions>
          </div>

          <div className="param-group">
            <div className="param-group__title">风机参数</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="使用型号">{experimentParams.turbine.model_used}</Descriptions.Item>
              <Descriptions.Item label="备选型号">{experimentParams.turbine.model_alternative}</Descriptions.Item>
              <Descriptions.Item label="风轮直径">{experimentParams.turbine.rotor_diameter} m</Descriptions.Item>
              <Descriptions.Item label="轮毂高度">{experimentParams.turbine.hub_height} m</Descriptions.Item>
              <Descriptions.Item label="额定功率(5MW)">{experimentParams.turbine.rated_power_5mw} kW</Descriptions.Item>
              <Descriptions.Item label="额定功率(6.25MW)">{experimentParams.turbine.rated_power_6mw} kW</Descriptions.Item>
              <Descriptions.Item label="切入风速">{experimentParams.turbine.cut_in_speed} m/s</Descriptions.Item>
              <Descriptions.Item label="切出风速">{experimentParams.turbine.cut_out_speed} m/s</Descriptions.Item>
              <Descriptions.Item label="额定风速(5MW)">{experimentParams.turbine.rated_speed_5mw} m/s</Descriptions.Item>
              <Descriptions.Item label="额定风速(6.25MW)">{experimentParams.turbine.rated_speed_6mw} m/s</Descriptions.Item>
              <Descriptions.Item label="5MW单台成本">{experimentParams.turbine.cost_5mw} 万元</Descriptions.Item>
              <Descriptions.Item label="6.25MW单台成本">{experimentParams.turbine.cost_6mw} 万元</Descriptions.Item>
              <Descriptions.Item label="基础建设成本">{experimentParams.turbine.foundation_cost} 万元/台</Descriptions.Item>
              <Descriptions.Item label="输电线路成本">{experimentParams.turbine.grid_cost_per_km} 万元/km</Descriptions.Item>
            </Descriptions>
          </div>

          <div className="param-group">
            <div className="param-group__title">风资源参数</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="数据高度">{experimentParams.wind.data_height} m</Descriptions.Item>
              <Descriptions.Item label="目标高度">{experimentParams.wind.target_height} m</Descriptions.Item>
              <Descriptions.Item label="风切变指数">{experimentParams.wind.shear_exponent}</Descriptions.Item>
              <Descriptions.Item label="换算系数">{experimentParams.wind.correction_factor}</Descriptions.Item>
              <Descriptions.Item label="空气密度">{experimentParams.wind.air_density} kg/m³</Descriptions.Item>
              <Descriptions.Item label="原始风速范围">{experimentParams.wind.data_wind_range}</Descriptions.Item>
              <Descriptions.Item label="换算后风速">{experimentParams.wind.corrected_wind_range}</Descriptions.Item>
            </Descriptions>
          </div>

          <div className="param-group">
            <div className="param-group__title">算法参数</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="布局算法">{experimentParams.algorithm.layout_optimization}</Descriptions.Item>
              <Descriptions.Item label="网格大小">{experimentParams.algorithm.grid_size}</Descriptions.Item>
              <Descriptions.Item label="风电场最小间距">{experimentParams.algorithm.min_farm_distance} km</Descriptions.Item>
            </Descriptions>
          </div>

          <div className="param-group">
            <div className="param-group__title">约束条件</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="风机最小间距">{experimentParams.constraints.min_spacing} m (5D)</Descriptions.Item>
              <Descriptions.Item label="风电场尺寸">{experimentParams.constraints.farm_size}</Descriptions.Item>
              <Descriptions.Item label="风速范围">{experimentParams.constraints.min_wind_speed}-{experimentParams.constraints.max_wind_speed} m/s</Descriptions.Item>
              <Descriptions.Item label="边界文件">{experimentParams.constraints.boundary}</Descriptions.Item>
            </Descriptions>
          </div>

          <div className="param-group" style={{ display: 'none' }}>
            <div className="param-group__title">经济参数</div>
            <Descriptions bordered size="small" column={3}>
              <Descriptions.Item label="折现率">{(experimentParams.economic.discount_rate * 100).toFixed(0)}%</Descriptions.Item>
              <Descriptions.Item label="项目寿命">{experimentParams.economic.project_lifetime} 年</Descriptions.Item>
              <Descriptions.Item label="年运维比例">{(experimentParams.economic.annual_om_ratio * 100).toFixed(0)}%</Descriptions.Item>
            </Descriptions>
          </div>
        </>
      )
    }
  ]

  return (
    <div className="page table-page">
      <div className="page-header">
        <h2>实验数据</h2>
        <p>风电场选址与布局优化结果数据记录</p>
      </div>
      <Tabs items={tabItems} />
    </div>
  )
}

export default TablePage
