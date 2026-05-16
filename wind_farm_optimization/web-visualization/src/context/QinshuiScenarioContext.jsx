import React, { createContext, useContext, useMemo, useState, useCallback } from 'react'
import { farms as defaultFarms, turbines as defaultTurbines } from '../qinshuiGeneratedData'

const QinshuiScenarioContext = createContext(null)

export function QinshuiScenarioProvider ({ children }) {
  const [customFarms, setCustomFarms] = useState(null)
  const [customTurbines, setCustomTurbines] = useState(null)
  const [meta, setMeta] = useState(null)

  const farms = customFarms ?? defaultFarms
  const turbines = customTurbines ?? defaultTurbines

  const isCustom = customFarms != null

  const reset = useCallback(() => {
    setCustomFarms(null)
    setCustomTurbines(null)
    setMeta(null)
  }, [])

  const runPipelineOptimization = useCallback(
    async (file, numFarms, turbinesPerFarm, fileName) => {
      const csvBase64 = await new Promise((resolve, reject) => {
        const r = new FileReader()
        r.onload = () => {
          const s = String(r.result)
          const i = s.indexOf(',')
          resolve(i >= 0 ? s.slice(i + 1) : s)
        }
        r.onerror = () => reject(r.error)
        r.readAsDataURL(file)
      })

      let res
      try {
        res = await fetch('/api/run-optimization-qinshui', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            csvBase64,
            fileName: fileName || file.name,
            numFarms,
            turbinesPerFarm,
            siteMethod: 'simple'
          })
        })
      } catch (e) {
        return {
          ok: false,
          error: `无法连接优化服务：${e.message}`
        }
      }

      if (!res.ok) {
        let msg = res.statusText
        try {
          const j = await res.json()
          msg = j.error || msg
        } catch {
          try {
            msg = await res.text()
          } catch (_) {}
        }
        return { ok: false, error: String(msg).slice(0, 4000) }
      }

      const data = await res.json()
      if (!data.farms?.length) {
        return { ok: false, error: '返回数据缺少 farms' }
      }

      setCustomFarms(data.farms)
      setCustomTurbines(data.turbines || {})
      setMeta({
        fileName: fileName || 'upload.csv',
        numFarms: data.farms.length,
        turbinesPerFarm,
        backend: true
      })
      return { ok: true }
    },
    []
  )

  const value = useMemo(
    () => ({
      farms,
      turbines,
      isCustom,
      meta,
      reset,
      runPipelineOptimization
    }),
    [farms, turbines, isCustom, meta, reset, runPipelineOptimization]
  )

  return (
    <QinshuiScenarioContext.Provider value={value}>
      {children}
    </QinshuiScenarioContext.Provider>
  )
}

export function useQinshuiScenario () {
  const ctx = useContext(QinshuiScenarioContext)
  if (!ctx) {
    throw new Error('useQinshuiScenario must be used within QinshuiScenarioProvider')
  }
  return ctx
}
