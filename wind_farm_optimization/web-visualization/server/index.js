import express from 'express'
import cors from 'cors'
import { spawnSync } from 'child_process'
import { fileURLToPath } from 'url'
import { dirname, join } from 'path'
import { readFileSync, unlinkSync, writeFileSync, existsSync } from 'fs'
import { tmpdir } from 'os'

const __filename = fileURLToPath(import.meta.url)
const __dirname = dirname(__filename)

function findProjectRoot () {
  let dir = __dirname
  for (let i = 0; i < 14; i++) {
    if (existsSync(join(dir, 'scripts', 'run_web_optimization.py'))) {
      return dir
    }
    const parent = dirname(dir)
    if (parent === dir) break
    dir = parent
  }
  return join(__dirname, '../../../..')
}

const PROJECT_ROOT = findProjectRoot()
const PY_SCRIPT = join(PROJECT_ROOT, 'scripts', 'run_web_optimization.py')
const PY_SCRIPT_QINGSHUI = join(PROJECT_ROOT, 'scripts', 'run_web_optimization_qinshui.py')

const app = express()
const PORT = process.env.PORT || 3001

app.use(cors())
/** Base64 体积约为原文件 4/3，大 CSV 需提高上限 */
app.use(express.json({ limit: '300mb' }))

app.get('/api/health', (req, res) => {
  res.json({ status: 'ok', timestamp: new Date().toISOString() })
})

/**
 * 通用优化管线调用
 */
function runOptimization (pyScript, req, res) {
  const csvBase64 = req.body?.csvBase64
  if (!csvBase64 || typeof csvBase64 !== 'string') {
    return res.status(400).json({ error: '请在 JSON 中提供 csvBase64（CSV 文件的 Base64）' })
  }

  const numFarms = Math.min(50, Math.max(1, parseInt(req.body.numFarms, 10) || 2))
  const turbinesPerFarm = Math.min(100, Math.max(1, parseInt(req.body.turbinesPerFarm, 10) || 8))
  const siteMethod = req.body.siteMethod === 'nsga2' ? 'nsga2' : 'simple'

  let buf
  try {
    buf = Buffer.from(csvBase64, 'base64')
  } catch {
    return res.status(400).json({ error: 'csvBase64 无法解码' })
  }
  if (!buf.length) {
    return res.status(400).json({ error: '解码后内容为空' })
  }

  const tmpPath = join(tmpdir(), `wfo-upload-${Date.now()}.csv`)
  try {
    writeFileSync(tmpPath, buf)
  } catch (e) {
    return res.status(500).json({ error: `写入临时文件失败: ${e.message}` })
  }

  const outJson = join(tmpdir(), `wfo-result-${Date.now()}.json`)
  const py = process.env.PYTHON || 'python'

  const args = [
    pyScript,
    '--input',
    tmpPath,
    '--output-json',
    outJson,
    '--num-farms',
    String(numFarms),
    '--turbines-per-farm',
    String(turbinesPerFarm),
    '--site-method',
    siteMethod
  ]

  const r = spawnSync(py, args, {
    cwd: PROJECT_ROOT,
    encoding: 'utf-8',
    env: { ...process.env, PYTHONUTF8: '1' },
    maxBuffer: 50 * 1024 * 1024
  })

  try {
    unlinkSync(tmpPath)
  } catch (_) {}

  if (r.error) {
    return res.status(500).json({
      error: `无法启动 Python: ${r.error.message}。请设置 PYTHON 环境变量或确保已安装 Python 并在 PATH 中。`
    })
  }

  if (r.status !== 0) {
    const errMsg = (r.stderr || r.stdout || `exit ${r.status}`).trim()
    return res.status(500).json({
      error: errMsg.slice(0, 8000) || '优化进程失败'
    })
  }

  let payload
  try {
    payload = JSON.parse(readFileSync(outJson, 'utf-8'))
  } catch (e) {
    return res.status(500).json({ error: `读取结果失败: ${e.message}` })
  } finally {
    try {
      unlinkSync(outJson)
    } catch (_) {}
  }

  res.json(payload)
}

/**
 * 长治市优化 API
 */
app.post('/api/run-optimization', (req, res) => {
  runOptimization(PY_SCRIPT, req, res)
})

/**
 * 沁水县优化 API
 */
app.post('/api/run-optimization-qinshui', (req, res) => {
  runOptimization(PY_SCRIPT_QINGSHUI, req, res)
})

app.use('/api/tiles', express.static(
  join(PROJECT_ROOT, 'tiles'),
  { maxAge: '30d', fallthrough: false }
))

app.use(express.static(join(__dirname, '../dist')))

app.get('*', (req, res) => {
  res.sendFile(join(__dirname, '../dist/index.html'))
})

const server = app.listen(PORT, '0.0.0.0', () => {
  server.timeout = 3600000
  console.log(`
╔════════════════════════════════════════════════════════════╗
║  长治市 API: POST /api/run-optimization
║  沁水县 API: POST /api/run-optimization-qinshui
║  端口: http://localhost:${PORT}
║  项目根: ${PROJECT_ROOT}
╚════════════════════════════════════════════════════════════╝
  `)
})
