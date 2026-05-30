import React, { useEffect, useRef, useState, useCallback } from 'react'
import { Switch, Divider, Upload, Button, InputNumber, message, Spin } from 'antd'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { substations, changzhiGeoJSON, editedGeoJSON, mapBounds, getStatistics } from '../qinshuiData'
import { useQinshuiScenario } from '../context/QinshuiScenarioContext'
import { createTileLayerWithFallback } from '../tileLayers'
import '../styles/map.scss'

const FARM_PALETTE = ['#52c41a', '#13c2c2', '#1890ff', '#eb2f96', '#faad14', '#722ed1', '#13a8a8', '#f5222d']

const MULTI_POPUP_OPTIONS = { autoClose: false, closeOnClick: false }

function farmColor (id) {
  return FARM_PALETTE[(id - 1) % FARM_PALETTE.length]
}

function QinshuiMapPage () {
  const { farms, turbines, isCustom, meta, reset, runPipelineOptimization } = useQinshuiScenario()
  const stats = getStatistics(farms, turbines)

  const mapContainerRef = useRef(null)
  const mapInstanceRef = useRef(null)
  const layersRef = useRef({})
  const [mapReady, setMapReady] = useState(false)

  const [layers, setLayers] = useState({
    qinshui: true,
    edited: true,
    farms: true,
    turbines: true,
    substations: true,
    connections: true
  })
  const layersVisRef = useRef(layers)
  layersVisRef.current = layers

  const [numFarms, setNumFarms] = useState(3)
  const [turbinesPerFarm, setTurbinesPerFarm] = useState(8)
  const [csvFile, setCsvFile] = useState(null)
  const [csvName, setCsvName] = useState('')
  const [optimizing, setOptimizing] = useState(false)

  const onUploadFile = useCallback(file => {
    setCsvFile(file)
    setCsvName(file.name)
    message.success(`已选择 ${file.name}`)
    return false
  }, [])

  const handleApply = useCallback(async () => {
    if (!csvFile) {
      message.warning('请先上传沁水县风力 CSV 文件')
      return
    }
    setOptimizing(true)
    message.loading('正在运行沁水县优化，过程大约需要几分钟，请耐心等待', 0)
    try {
      const r = await runPipelineOptimization(
        csvFile,
        numFarms,
        turbinesPerFarm,
        csvName
      )
      message.destroy()
      if (r.ok) {
        message.success('沁水县优化完成，地图与表格已更新')
        if (r.warning) {
          message.warning(r.warning, 8)
        }
      } else {
        message.error(r.error, 8)
      }
    } catch (e) {
      message.destroy()
      message.error(e?.message || String(e), 6)
    } finally {
      setOptimizing(false)
    }
  }, [csvFile, numFarms, turbinesPerFarm, csvName, runPipelineOptimization])

  const handleReset = useCallback(() => {
    reset()
    setCsvFile(null)
    setCsvName('')
    message.info('已恢复默认数据')
  }, [reset])

  // 初始化地图
  useEffect(() => {
    const container = mapContainerRef.current
    if (!container) return

    const timer = setTimeout(() => {
      const map = L.map(container, {
        center: [35.72, 112.36],
        zoom: 9,
        zoomControl: false,
        closePopupOnClick: false
      })
      mapInstanceRef.current = map

      L.control.zoom({ position: 'topright' }).addTo(map)

      createTileLayerWithFallback(map, 'local')

      const substationsLayer = L.layerGroup()
      substations.forEach(s => {
        L.circleMarker([s.latitude, s.longitude], {
          radius: 8,
          color: '#fff',
          weight: 2,
          fillColor: '#ff4d4f',
          fillOpacity: 0.9
        }).addTo(substationsLayer).bindPopup(
          `
          <div class="popup-content">
            <div class="popup-content__title">${s.name}</div>
            <div class="popup-content__info">
              <div>位置: (${s.latitude.toFixed(5)}, ${s.longitude.toFixed(5)})</div>
            </div>
          </div>
        `,
          MULTI_POPUP_OPTIONS
        )
      })

      const qingshuiLayer = changzhiGeoJSON
        ? L.geoJSON(changzhiGeoJSON, {
            style: {
              color: '#722ed1',
              weight: 2,
              fillColor: '#722ed1',
              fillOpacity: 0.05,
              dashArray: '8, 4'
            }
          })
        : null

      const editedLayer = editedGeoJSON
        ? L.geoJSON(editedGeoJSON, {
            style: {
              color: '#fa8c16',
              weight: 2,
              fillColor: '#fa8c16',
              fillOpacity: 0.1,
              dashArray: '5, 5'
            }
          })
        : null

      layersRef.current.substations = substationsLayer
      layersRef.current.qingshui = qingshuiLayer
      layersRef.current.edited = editedLayer
      substationsLayer.addTo(map)
      if (qingshuiLayer && layersVisRef.current.qingshui) qingshuiLayer.addTo(map)
      if (editedLayer && layersVisRef.current.edited) editedLayer.addTo(map)

      if (qingshuiLayer) {
        map.fitBounds(qingshuiLayer.getBounds(), { padding: [20, 20] })
      } else {
        map.fitBounds(
          [
            [mapBounds.min_lat, mapBounds.min_lon],
            [mapBounds.max_lat, mapBounds.max_lon]
          ],
          { padding: [20, 20] }
        )
      }

      setTimeout(() => map.invalidateSize(), 100)
      setMapReady(true)
    }, 100)

    return () => {
      clearTimeout(timer)
      if (mapInstanceRef.current) {
        mapInstanceRef.current.remove()
        mapInstanceRef.current = null
      }
      setMapReady(false)
    }
  }, [])

  // 风电场 / 风机 / 连线
  useEffect(() => {
    if (!mapReady || !mapInstanceRef.current) return
    const map = mapInstanceRef.current

    ;['farms', 'turbines', 'connections'].forEach(key => {
      const lyr = layersRef.current[key]
      if (lyr && map.hasLayer(lyr)) map.removeLayer(lyr)
    })

    const farmsLayer = L.layerGroup()
    const turbinesLayer = L.layerGroup()
    const connectionsLayer = L.layerGroup()

    farms.forEach(farm => {
      const color = farmColor(farm.id)

      L.rectangle(
        [
          [farm.min_lat, farm.min_lon],
          [farm.max_lat, farm.max_lon]
        ],
        {
          color,
          weight: 2,
          fillColor: color,
          fillOpacity: 0.15
        }
      )
        .addTo(farmsLayer)
        .bindPopup(
          `
          <div class="popup-content">
            <div class="popup-content__title">风电场 ${farm.id}</div>
            <div class="popup-content__info">
              <div>中心: (${farm.center_lat.toFixed(5)}N, ${farm.center_lon.toFixed(5)}E)</div>
              <div>平均风速: ${farm.avg_wind_speed.toFixed(2)} m/s</div>
              <div>年发电量: ${farm.annual_energy_gwh.toFixed(2)} GWh</div>
              <div>度电成本: ${farm.lcoe.toFixed(4)} 元/kWh</div>
              <div>接入站: ${farm.nearest_substation} (${farm.distance_to_substation.toFixed(1)}km)</div>
            </div>
          </div>
        `,
          MULTI_POPUP_OPTIONS
        )

      const farmTurbines = turbines[farm.id] || []
      farmTurbines.forEach(t => {
        L.circleMarker([t.latitude, t.longitude], {
          radius: 6,
          color: '#fff',
          weight: 2,
          fillColor: color,
          fillOpacity: 0.9
        })
          .addTo(turbinesLayer)
          .bindPopup(
            `
            <div class="popup-content">
              <div class="popup-content__title">风机 #${t.id} (风电场${farm.id})</div>
              <div class="popup-content__info">
                <div>位置: (${t.latitude.toFixed(5)}, ${t.longitude.toFixed(5)})</div>
              </div>
            </div>
          `,
            MULTI_POPUP_OPTIONS
          )
      })

      const nearestSub = substations.find(s => s.name === farm.nearest_substation)
      if (nearestSub) {
        L.polyline(
          [
            [farm.center_lat, farm.center_lon],
            [nearestSub.latitude, nearestSub.longitude]
          ],
          {
            color,
            weight: 1.5,
            dashArray: '6, 6',
            opacity: 0.6
          }
        ).addTo(connectionsLayer)
      }
    })

    layersRef.current.farms = farmsLayer
    layersRef.current.turbines = turbinesLayer
    layersRef.current.connections = connectionsLayer

    const vis = layersVisRef.current
    if (vis.farms) farmsLayer.addTo(map)
    if (vis.turbines) turbinesLayer.addTo(map)
    if (vis.connections) connectionsLayer.addTo(map)

    if (farms.length) {
      let minLat = Infinity
      let maxLat = -Infinity
      let minLon = Infinity
      let maxLon = -Infinity
      farms.forEach(f => {
        minLat = Math.min(minLat, f.min_lat)
        maxLat = Math.max(maxLat, f.max_lat)
        minLon = Math.min(minLon, f.min_lon)
        maxLon = Math.max(maxLon, f.max_lon)
      })
      map.fitBounds(
        [
          [minLat, minLon],
          [maxLat, maxLon]
        ],
        { padding: [48, 48] }
      )
    }
  }, [mapReady, farms, turbines])

  const toggleLayer = useCallback((key, checked) => {
    setLayers(prev => ({ ...prev, [key]: checked }))
    const layer = layersRef.current[key]
    if (layer && mapInstanceRef.current) {
      if (checked) {
        layer.addTo(mapInstanceRef.current)
      } else {
        mapInstanceRef.current.removeLayer(layer)
      }
    }
  }, [])

  const focusFarm = useCallback(farm => {
    mapInstanceRef.current?.fitBounds(
      [
        [farm.min_lat, farm.min_lon],
        [farm.max_lat, farm.max_lon]
      ],
      { padding: [40, 40] }
    )
  }, [])

  const focusSubstation = useCallback(s => {
    mapInstanceRef.current?.setView([s.latitude, s.longitude], 11)
  }, [])

  return (
    <div className="map-page">
      <div className="map-page__sidebar">
        <div className="layer-control" style={{ marginBottom: 12 }}>
          <Upload accept=".csv,text/csv" beforeUpload={onUploadFile} showUploadList={false}>
            <Button block size="small" disabled={optimizing}>
              {csvName ? `已选: ${csvName}` : '上传沁水县风力 CSV'}
            </Button>
          </Upload>
          <div style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span style={{ fontSize: 12, color: '#666' }}>风电场数</span>
            <InputNumber min={1} max={20} size="small" value={numFarms} onChange={v => setNumFarms(v ?? 1)} disabled={optimizing} />
            <span style={{ fontSize: 12, color: '#666' }}>单场风机</span>
            <InputNumber min={1} max={80} size="small" value={turbinesPerFarm} onChange={v => setTurbinesPerFarm(v ?? 1)} disabled={optimizing} />
          </div>
          <div style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center' }}>
            <Button type="primary" size="small" onClick={handleApply} disabled={!csvFile || optimizing} loading={optimizing}>
              运行优化并应用
            </Button>
            <Button size="small" onClick={handleReset} disabled={!isCustom || optimizing}>
              恢复默认
            </Button>
            {optimizing && <Spin size="small" />}
          </div>
          {isCustom && meta && (
            <div style={{ marginTop: 8, fontSize: 12, color: '#666' }}>
              当前：{meta.fileName} ·
              {meta.requestedNumFarms && meta.requestedNumFarms !== meta.numFarms
                ? ` 返回 ${meta.numFarms}/${meta.requestedNumFarms} 场 × ${meta.turbinesPerFarm} 机`
                : ` ${meta.numFarms} 场 × ${meta.turbinesPerFarm} 机`}
            </div>
          )}
          {isCustom && meta?.warning && (
            <div style={{ marginTop: 6, fontSize: 12, color: '#d46b08' }}>
              原因：{meta.warning}
            </div>
          )}
          {!farms.length && !isCustom && (
            <div style={{ marginTop: 8, fontSize: 12, color: '#999' }}>
              沁水县暂无默认数据，请上传 CSV 运行优化
            </div>
          )}
        </div>

        <div className="stat-card highlight" style={{ marginBottom: 16 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: 12 }}>
            <div>
              <div className="stat-card__value">{stats.totalAEP}</div>
              <div className="stat-card__label">年发电量(GWh)</div>
            </div>
            <div>
              <div className="stat-card__value">{stats.totalTurbines}</div>
              <div className="stat-card__label">风机数量</div>
            </div>
            <div>
              <div className="stat-card__value">{stats.avgLCOE}</div>
              <div className="stat-card__label">度电成本(元)</div>
            </div>
          </div>
        </div>

        <div className="layer-control">
          <div className="layer-control__title">图层控制</div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#722ed1' }}></span>沁水县范围
            </span>
            <Switch size="small" checked={layers.qingshui} onChange={v => toggleLayer('qingshui', v)} />
          </div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#fa8c16' }}></span>可用区域范围
            </span>
            <Switch size="small" checked={layers.edited} onChange={v => toggleLayer('edited', v)} />
          </div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#52c41a' }}></span>风电场
            </span>
            <Switch size="small" checked={layers.farms} onChange={v => toggleLayer('farms', v)} />
          </div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#333' }}></span>风机位置
            </span>
            <Switch size="small" checked={layers.turbines} onChange={v => toggleLayer('turbines', v)} />
          </div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#ff4d4f' }}></span>接入站
            </span>
            <Switch size="small" checked={layers.substations} onChange={v => toggleLayer('substations', v)} />
          </div>
          <div className="layer-control__item">
            <span className="label">
              <span className="color-dot" style={{ background: '#999', borderRadius: 0, height: 2 }}></span>连接线
            </span>
            <Switch size="small" checked={layers.connections} onChange={v => toggleLayer('connections', v)} />
          </div>
        </div>

        <Divider style={{ margin: '12px 0' }} />

        <div className="layer-control__title">风电场</div>
        {farms.map(farm => (
          <div key={farm.id} className={`farm-card farm-${farm.id}`} onClick={() => focusFarm(farm)}>
            <div className="farm-card__title">风电场 {farm.id}</div>
            <div className="farm-card__stats">
              <span>
                风速: <strong>{farm.avg_wind_speed.toFixed(2)} m/s</strong>
              </span>
              <span>
                接入: <strong>{farm.nearest_substation}</strong>
              </span>
              <span>
                距离: <strong>{farm.distance_to_substation.toFixed(1)} km</strong>
              </span>
            </div>
          </div>
        ))}

        <Divider style={{ margin: '12px 0' }} />

        <div className="layer-control__title">接入站</div>
        {substations.map((s, i) => (
          <div key={i} className="substation-item" onClick={() => focusSubstation(s)}>
            <span className="dot"></span>
            {s.name} ({s.latitude.toFixed(2)}, {s.longitude.toFixed(2)})
          </div>
        ))}
      </div>

      <div className="map-page__content">
        <div id="qingshui-map" ref={mapContainerRef} style={{ width: '100%', height: '100%', minHeight: '600px' }} />
        <div className="map-legend">
          <div className="map-legend__title">图例</div>
          {farms.map(f => (
            <div key={f.id} className="map-legend__item">
              <span className="symbol" style={{ background: farmColor(f.id) }}></span>风电场 {f.id}
            </div>
          ))}
          <div className="map-legend__item">
            <span className="symbol" style={{ background: '#ff4d4f' }}></span>接入站
          </div>
          <div className="map-legend__item">
            <span className="line" style={{ borderColor: '#fa8c16' }}></span>可用区域
          </div>
          <div className="map-legend__item">
            <span className="line" style={{ borderColor: '#722ed1' }}></span>沁水县范围
          </div>
        </div>
      </div>
    </div>
  )
}

export default QinshuiMapPage
