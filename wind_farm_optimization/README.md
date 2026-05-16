# 长治地区风电场选址与布局优化

基于改进NSGA-II和GA-PSO算法的风电场选址与风机布局优化系统。

## 项目结构

```
wind_farm_optimization/
├── README.md                 # 项目说明
├── requirements.txt          # 依赖包
├── main.py                   # 主程序入口
├── config/
│   └── params.py            # 配置参数
├── docs/
│   └── 实验方法文档.md       # 详细方法文档
├── src/
│   ├── data_preprocessing.py # 数据预处理
│   ├── site_selection/       # 风电场选址优化
│   │   ├── scoring.py       # 评分系统
│   │   ├── nsga2.py         # NSGA-II算法
│   │   └── optimizer.py     # 选址优化器
│   ├── layout_optimization/ # 风机布局优化
│   │   ├── wake_model.py    # Jensen尾流模型
│   │   ├── power_model.py   # 功率计算模型
│   │   ├── ga_pso.py        # GA-PSO算法
│   │   └── optimizer.py     # 布局优化器
│   └── utils/               # 工具函数
│       ├── geo_utils.py     # 地理计算
│       └── wind_utils.py    # 风能计算
└── outputs/                 # 输出结果
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 准备数据

将风速数据CSV文件放置在父目录，命名为 `edited_wind-speed_100m.csv`。

数据格式要求:
- `latitude`: 纬度
- `longitude`: 经度
- `wind_speed` 或 `value`: 风速 (m/s)

### 3. 运行优化

```bash
python main.py
```

## 实验目标

| 项目 | 数量 |
|------|------|
| 风电场数量 | 3 个 |
| 单场风机数量 | 8 台 |
| 风机总数 | 24 台 |
| 单机容量 | 5.0 / 6.25 MW |
| 总装机容量 | 120~150 MW |

## 主要算法

### 风电场选址优化 - 改进NSGA-II

多目标优化:
- 目标1: 最大化风速/发电功率
- 目标2: 最小化到接入站距离

### 风机布局优化 - 改进GA-PSO

单目标优化:
- 目标: 最小化度电成本 (LCOE)
- 约束: 风机间距 ≥ 5D (1000m)
- 考虑: Jensen尾流效应

## 输出结果

运行后在 `outputs/run_YYYYMMDD_HHMMSS/` 目录生成:
- `selected_wind_farms.csv`: 风电场选址结果
- `farm_X_turbines.csv`: 各风电场风机坐标
- `optimization_report.md`: 完整报告

## 参数配置

主要参数在 `config/params.py` 中配置:

```python
# 风机参数
rotor_diameter = 200  # 风轮直径 (m)
hub_height = 110      # 轮毂高度 (m)
rated_power = 5000    # 额定功率 (kW)

# 约束条件
min_spacing = 1000    # 最小间距 (m)
farm_width = 4000     # 风电场宽度 (m)

# 算法参数
population_size = 100 # 种群规模
max_iterations = 500  # 最大迭代次数
```

## 参考文献

- 王浩波. 风电场选址与复杂地形风电机组布局优化方法研究[D]. 天津理工大学, 2025.
- 远景能源 EN-200 系列风机产品说明书

## 许可证

MIT License
