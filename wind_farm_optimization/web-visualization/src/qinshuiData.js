import { farms as defaultFarms, turbines as defaultTurbines } from './qinshuiGeneratedData'

export { farms, turbines } from './qinshuiGeneratedData'
export { substations, changzhiGeoJSON, editedGeoJSON, mapBounds, experimentParams } from './qinshuiParams'

/**
 * @param {typeof defaultFarms} [farmsList]
 * @param {typeof defaultTurbines} [turbinesMap]
 */
export const getStatistics = (farmsList = defaultFarms, turbinesMap = defaultTurbines) => {
  if (!farmsList?.length) {
    return {
      totalCapacity: '0',
      totalAEP: '0',
      avgLCOE: '0',
      avgWindSpeed: '0',
      avgCapacityFactor: '0',
      totalTurbines: 0,
      totalInvestment: '0'
    }
  }
  const totalCapacity = farmsList.reduce((sum, f) => sum + f.capacity_mw, 0)
  const totalAEP = farmsList.reduce((sum, f) => sum + f.annual_energy_gwh, 0)
  const avgLCOE =
    totalAEP > 0
      ? farmsList.reduce((sum, f) => sum + f.lcoe * f.annual_energy_gwh, 0) / totalAEP
      : 0
  const avgWindSpeed = farmsList.reduce((sum, f) => sum + f.avg_wind_speed, 0) / farmsList.length
  const avgCapacityFactor =
    farmsList.reduce((sum, f) => sum + f.capacity_factor, 0) / farmsList.length
  const totalTurbines = Object.values(turbinesMap).flat().length
  const totalInvestment = farmsList.reduce((sum, f) => sum + f.total_investment, 0)

  return {
    totalCapacity: totalCapacity.toFixed(1),
    totalAEP: totalAEP.toFixed(2),
    avgLCOE: avgLCOE.toFixed(4),
    avgWindSpeed: avgWindSpeed.toFixed(2),
    avgCapacityFactor: (avgCapacityFactor * 100).toFixed(1),
    totalTurbines,
    totalInvestment: (totalInvestment / 10000).toFixed(2)
  }
}
