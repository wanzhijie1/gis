# 长治风电场选址与布局（独立整合包）

本目录为从 `长治gis/wind_farm_optimization` 抽出的**可单独拷贝/部署**副本，**原 `wind_farm_optimization` 文件夹未删除**。

## 目录结构

| 路径 | 说明 |
|------|------|
| `edited_wind-speed_100m.csv` | 默认风速输入（与 `main.py` 约定路径一致） |
| `changzhi-edited.geojson` | 可选开发区域（与管线默认路径一致） |
| `wind_farm_optimization/` | Python 管线 + `web-visualization` 前端源码 |

未包含：`outputs/` 历史结果、`node_modules/`（前端需 `npm install`）。

## Python

```bash
cd wind_farm_optimization
pip install -r requirements.txt
python main.py
```

## Web 前端

```bash
cd wind_farm_optimization/web-visualization
npm install
npm run dev
```

上传 CSV 调用本机优化时，另开终端：`npm run server`。

## 与上游目录同步

本包中的 `wind_farm_optimization/` 由脚本从同级目录 **`../wind_farm_optimization`** 复制而来（不含 `outputs`、`node_modules` 等）。若在 IDE 中未立即看到子文件，可在资源管理器中刷新，或在 **长治gis 根目录**（当前工作目录需为该目录）执行：

```bash
python changzhi-wind-farm/sync.py
```

或：

```powershell
powershell -ExecutionPolicy Bypass -File .\changzhi-wind-farm\sync_from_upstream.ps1
```

之后可将整个 `changzhi-wind-farm` 文件夹单独拷贝到其他机器使用。
