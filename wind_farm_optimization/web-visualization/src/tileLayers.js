import L from 'leaflet'

const TILE_PROVIDERS = {
  local: {
    url: '/api/tiles/{z}/{x}/{y}.png',
    options: {
      maxZoom: 18,
      attribution: ''
    }
  },
  amap: {
    url: 'https://webrd0{s}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={x}&y={y}&z={z}',
    options: {
      subdomains: '1234',
      maxZoom: 18,
      attribution: ''
    }
  },
  geoq: {
    url: 'https://map.geoq.cn/ArcGIS/rest/services/ChinaOnlineCommunity/MapServer/tile/{z}/{y}/{x}',
    options: {
      maxZoom: 16,
      attribution: ''
    }
  },
  carto: {
    url: 'https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png',
    options: {
      subdomains: 'abcd',
      maxZoom: 19,
      attribution: ''
    }
  }
}

const FALLBACK_ORDER = ['local', 'amap', 'geoq', 'carto']

const ERROR_TILE = 'data:image/svg+xml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHdpZHRoPSIyNTYiIGhlaWdodD0iMjU2Ij48cmVjdCB3aWR0aD0iMjU2IiBoZWlnaHQ9IjI1NiIgZmlsbD0iI2Y1ZjVmNSIvPjwvc3ZnPg=='

export function createTileLayerWithFallback(map, preferred = 'local') {
  const order = [preferred, ...FALLBACK_ORDER.filter(k => k !== preferred)]
  let activeLayer = null
  let currentIndex = 0

  function tryNext() {
    if (currentIndex >= order.length) {
      currentIndex = 0
    }

    const provider = TILE_PROVIDERS[order[currentIndex]]
    if (!provider) return

    if (activeLayer && map.hasLayer(activeLayer)) {
      map.removeLayer(activeLayer)
    }

    let failCount = 0
    const FAIL_THRESHOLD = 3

    const layer = L.tileLayer(provider.url, {
      ...provider.options,
      errorTileUrl: ERROR_TILE
    })

    layer.on('tileerror', () => {
      failCount++
      if (failCount >= FAIL_THRESHOLD && currentIndex < order.length - 1) {
        currentIndex++
        tryNext()
      }
    })

    layer.addTo(map)
    activeLayer = layer
  }

  tryNext()
  return {
    getActiveLayer: () => activeLayer,
    switchTo: (providerKey) => {
      const idx = order.indexOf(providerKey)
      if (idx >= 0) {
        currentIndex = idx
      } else {
        currentIndex = 0
      }
      tryNext()
    }
  }
}

export function createTileLayer(providerKey = 'local') {
  const provider = TILE_PROVIDERS[providerKey]
  if (!provider) {
    console.warn(`Unknown tile provider: ${providerKey}, falling back to local`)
    return L.tileLayer(TILE_PROVIDERS.local.url, TILE_PROVIDERS.local.options)
  }
  return L.tileLayer(provider.url, provider.options)
}

export { TILE_PROVIDERS }
