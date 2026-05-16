"""
可视化模块
Visualization Module

功能:
1. 生成风电场布局图
2. 生成统计图表
3. 生成交互式HTML地图
"""

import numpy as np
import pandas as pd
from pathlib import Path
from typing import List, Dict, Optional
import json

# 尝试导入可视化库
try:
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    from matplotlib.font_manager import FontProperties
    # 设置中文字体
    plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'Arial Unicode MS']
    plt.rcParams['axes.unicode_minus'] = False
    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False
    print("警告: matplotlib未安装，部分图表功能不可用")


class WindFarmVisualizer:
    """风电场可视化器"""
    
    def __init__(self, output_dir: str):
        """
        初始化可视化器
        
        Args:
            output_dir: 输出目录
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def plot_farm_layout(
        self,
        farm_id: int,
        turbine_positions: List[Dict],
        farm_bounds: Dict,
        wind_direction: float = 270,
        save: bool = True
    ) -> Optional[str]:
        """
        绘制单个风电场布局图
        
        Args:
            farm_id: 风电场编号
            turbine_positions: 风机位置列表
            farm_bounds: 风电场边界
            wind_direction: 风向
            save: 是否保存
        
        Returns:
            保存的文件路径
        """
        if not HAS_MATPLOTLIB:
            return None
        
        fig, ax = plt.subplots(figsize=(10, 10))
        
        # 绘制风电场边界
        width = farm_bounds['max_lon'] - farm_bounds['min_lon']
        height = farm_bounds['max_lat'] - farm_bounds['min_lat']
        
        rect = patches.Rectangle(
            (farm_bounds['min_lon'], farm_bounds['min_lat']),
            width, height,
            linewidth=2,
            edgecolor='green',
            facecolor='lightgreen',
            alpha=0.3,
            label='风电场范围'
        )
        ax.add_patch(rect)
        
        # 绘制风机
        for t in turbine_positions:
            circle = plt.Circle(
                (t['longitude'], t['latitude']),
                0.003,  # 约300m半径
                color='blue',
                alpha=0.7
            )
            ax.add_patch(circle)
            ax.annotate(
                f"{t['id']}",
                (t['longitude'], t['latitude']),
                ha='center', va='center',
                fontsize=8, fontweight='bold',
                color='white'
            )
        
        # 绘制风向箭头
        center_lon = (farm_bounds['min_lon'] + farm_bounds['max_lon']) / 2
        center_lat = farm_bounds['max_lat'] + 0.01
        wind_rad = np.radians(wind_direction + 180)
        arrow_len = 0.02
        ax.annotate(
            '', 
            xy=(center_lon + arrow_len * np.cos(wind_rad), 
                center_lat + arrow_len * np.sin(wind_rad)),
            xytext=(center_lon, center_lat),
            arrowprops=dict(arrowstyle='->', color='red', lw=2)
        )
        ax.text(center_lon, center_lat + 0.015, f'风向: {wind_direction}°', 
                ha='center', fontsize=10, color='red')
        
        ax.set_xlim(farm_bounds['min_lon'] - 0.01, farm_bounds['max_lon'] + 0.01)
        ax.set_ylim(farm_bounds['min_lat'] - 0.01, farm_bounds['max_lat'] + 0.02)
        ax.set_aspect('equal')
        ax.set_xlabel('经度 (°E)', fontsize=12)
        ax.set_ylabel('纬度 (°N)', fontsize=12)
        ax.set_title(f'风电场 {farm_id} 风机布局图', fontsize=14, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend(loc='upper left')
        
        if save:
            filepath = self.output_dir / f'farm_{farm_id}_layout.png'
            plt.savefig(filepath, dpi=150, bbox_inches='tight')
            plt.close()
            return str(filepath)
        else:
            plt.show()
            return None
    
    def plot_all_farms_overview(
        self,
        farms: List[Dict],
        substations: List[Dict],
        save: bool = True
    ) -> Optional[str]:
        """
        绘制所有风电场总览图
        
        Args:
            farms: 风电场列表
            substations: 接入站列表
            save: 是否保存
        
        Returns:
            保存的文件路径
        """
        if not HAS_MATPLOTLIB:
            return None
        
        fig, ax = plt.subplots(figsize=(14, 12))
        
        # 绘制接入站
        for s in substations:
            ax.scatter(s['longitude'], s['latitude'], 
                      c='red', s=200, marker='^', zorder=5,
                      edgecolors='darkred', linewidths=2)
            ax.annotate(s['name'], (s['longitude'], s['latitude']),
                       xytext=(5, 5), textcoords='offset points',
                       fontsize=10, fontweight='bold', color='darkred')
        
        # 绘制风电场
        colors = ['#3498db', '#2ecc71', '#9b59b6']
        for i, farm in enumerate(farms):
            # 绘制边界
            rect = patches.Rectangle(
                (farm['min_lon'], farm['min_lat']),
                farm['max_lon'] - farm['min_lon'],
                farm['max_lat'] - farm['min_lat'],
                linewidth=2,
                edgecolor=colors[i % len(colors)],
                facecolor=colors[i % len(colors)],
                alpha=0.3,
                label=f"风电场 {farm['id']}"
            )
            ax.add_patch(rect)
            
            # 标注中心
            ax.scatter(farm['center_lon'], farm['center_lat'],
                      c=colors[i % len(colors)], s=100, marker='o', zorder=4)
            ax.annotate(f"风电场{farm['id']}\n{farm['avg_wind_speed']:.1f}m/s",
                       (farm['center_lon'], farm['center_lat']),
                       xytext=(0, -20), textcoords='offset points',
                       ha='center', fontsize=9, fontweight='bold')
            
            # 绘制到接入站的连线
            ax.plot([farm['center_lon'], farm['nearest_substation_lon']],
                   [farm['center_lat'], farm['nearest_substation_lat']],
                   '--', color=colors[i % len(colors)], alpha=0.5, linewidth=1)
        
        # 设置图形属性
        all_lons = [s['longitude'] for s in substations] + [f['center_lon'] for f in farms]
        all_lats = [s['latitude'] for s in substations] + [f['center_lat'] for f in farms]
        
        margin = 0.1
        ax.set_xlim(min(all_lons) - margin, max(all_lons) + margin)
        ax.set_ylim(min(all_lats) - margin, max(all_lats) + margin)
        
        ax.set_xlabel('经度 (°E)', fontsize=12)
        ax.set_ylabel('纬度 (°N)', fontsize=12)
        ax.set_title('长治地区风电场选址总览图', fontsize=16, fontweight='bold')
        ax.grid(True, alpha=0.3)
        ax.legend(loc='upper left', fontsize=10)
        
        # 添加图例说明
        ax.scatter([], [], c='red', s=100, marker='^', label='接入站')
        ax.legend(loc='upper left')
        
        if save:
            filepath = self.output_dir / 'farms_overview.png'
            plt.savefig(filepath, dpi=150, bbox_inches='tight')
            plt.close()
            return str(filepath)
        else:
            plt.show()
            return None
    
    def plot_statistics(
        self,
        farms_data: List[Dict],
        save: bool = True
    ) -> Optional[str]:
        """
        绘制统计图表
        
        Args:
            farms_data: 风电场数据列表
            save: 是否保存
        
        Returns:
            保存的文件路径
        """
        if not HAS_MATPLOTLIB:
            return None
        
        fig, axes = plt.subplots(2, 2, figsize=(14, 12))
        
        farm_names = [f"风电场{d['id']}" for d in farms_data]
        
        # 1. 风速对比
        ax1 = axes[0, 0]
        wind_speeds = [d['avg_wind_speed'] for d in farms_data]
        bars1 = ax1.bar(farm_names, wind_speeds, color=['#3498db', '#2ecc71', '#9b59b6'])
        ax1.set_ylabel('平均风速 (m/s)', fontsize=11)
        ax1.set_title('各风电场平均风速对比', fontsize=12, fontweight='bold')
        ax1.set_ylim(0, max(wind_speeds) * 1.2)
        for bar, v in zip(bars1, wind_speeds):
            ax1.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.1,
                    f'{v:.2f}', ha='center', fontsize=10)
        
        # 2. 装机容量
        ax2 = axes[0, 1]
        capacities = [d['capacity_mw'] for d in farms_data]
        bars2 = ax2.bar(farm_names, capacities, color=['#3498db', '#2ecc71', '#9b59b6'])
        ax2.set_ylabel('装机容量 (MW)', fontsize=11)
        ax2.set_title('各风电场装机容量', fontsize=12, fontweight='bold')
        ax2.set_ylim(0, max(capacities) * 1.2)
        for bar, v in zip(bars2, capacities):
            ax2.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.5,
                    f'{v:.1f}', ha='center', fontsize=10)
        
        # 3. 年发电量
        ax3 = axes[1, 0]
        aep = [d['annual_energy_gwh'] for d in farms_data]
        bars3 = ax3.bar(farm_names, aep, color=['#3498db', '#2ecc71', '#9b59b6'])
        ax3.set_ylabel('年发电量 (GWh)', fontsize=11)
        ax3.set_title('各风电场年发电量', fontsize=12, fontweight='bold')
        ax3.set_ylim(0, max(aep) * 1.2)
        for bar, v in zip(bars3, aep):
            ax3.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.005,
                    f'{v:.3f}', ha='center', fontsize=10)
        
        # 4. 度电成本
        ax4 = axes[1, 1]
        lcoe = [d['lcoe'] for d in farms_data]
        bars4 = ax4.bar(farm_names, lcoe, color=['#3498db', '#2ecc71', '#9b59b6'])
        ax4.set_ylabel('度电成本 (元/kWh)', fontsize=11)
        ax4.set_title('各风电场度电成本对比', fontsize=12, fontweight='bold')
        ax4.set_ylim(0, max(lcoe) * 1.2)
        for bar, v in zip(bars4, lcoe):
            ax4.text(bar.get_x() + bar.get_width()/2, bar.get_height() + 0.01,
                    f'{v:.4f}', ha='center', fontsize=10)
        
        plt.tight_layout()
        
        if save:
            filepath = self.output_dir / 'statistics.png'
            plt.savefig(filepath, dpi=150, bbox_inches='tight')
            plt.close()
            return str(filepath)
        else:
            plt.show()
            return None


def generate_html_map(
    farms: List[Dict],
    turbines: Dict[int, List[Dict]],
    substations: List[Dict],
    output_path: str,
    title: str = "长治地区风电场选址与布局优化结果"
) -> str:
    """
    生成交互式HTML地图
    
    Args:
        farms: 风电场列表
        turbines: 风机位置字典 {farm_id: [turbine_list]}
        substations: 接入站列表
        output_path: 输出文件路径
        title: 页面标题
    
    Returns:
        输出文件路径
    """
    # 计算地图中心
    all_lats = [f['center_lat'] for f in farms] + [s['latitude'] for s in substations]
    all_lons = [f['center_lon'] for f in farms] + [s['longitude'] for s in substations]
    center_lat = sum(all_lats) / len(all_lats)
    center_lon = sum(all_lons) / len(all_lons)
    
    # 准备数据
    farms_json = json.dumps(farms, ensure_ascii=False)
    turbines_json = json.dumps(turbines, ensure_ascii=False)
    substations_json = json.dumps(substations, ensure_ascii=False)
    
    html_content = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
    <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            background: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            text-align: center;
            box-shadow: 0 2px 10px rgba(0,0,0,0.2);
        }}
        .header h1 {{
            font-size: 28px;
            margin-bottom: 10px;
        }}
        .header p {{
            font-size: 14px;
            opacity: 0.9;
        }}
        .container {{
            display: flex;
            height: calc(100vh - 100px);
        }}
        .sidebar {{
            width: 350px;
            background: white;
            overflow-y: auto;
            box-shadow: 2px 0 10px rgba(0,0,0,0.1);
        }}
        .panel {{
            padding: 15px;
            border-bottom: 1px solid #eee;
        }}
        .panel h3 {{
            color: #333;
            margin-bottom: 10px;
            font-size: 16px;
            display: flex;
            align-items: center;
        }}
        .panel h3 .icon {{
            width: 24px;
            height: 24px;
            margin-right: 8px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 12px;
            color: white;
        }}
        .farm-card {{
            background: #f8f9fa;
            border-radius: 8px;
            padding: 12px;
            margin-bottom: 10px;
            cursor: pointer;
            transition: all 0.3s;
            border-left: 4px solid #3498db;
        }}
        .farm-card:hover {{
            background: #e9ecef;
            transform: translateX(5px);
        }}
        .farm-card.farm-1 {{ border-left-color: #3498db; }}
        .farm-card.farm-2 {{ border-left-color: #2ecc71; }}
        .farm-card.farm-3 {{ border-left-color: #9b59b6; }}
        .farm-card h4 {{
            color: #333;
            margin-bottom: 8px;
        }}
        .farm-card .stats {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 5px;
            font-size: 12px;
        }}
        .farm-card .stat {{
            color: #666;
        }}
        .farm-card .stat strong {{
            color: #333;
        }}
        .substation-item {{
            display: flex;
            align-items: center;
            padding: 8px;
            background: #fff5f5;
            border-radius: 5px;
            margin-bottom: 5px;
            cursor: pointer;
            transition: background 0.3s;
        }}
        .substation-item:hover {{
            background: #ffe0e0;
        }}
        .substation-item .marker {{
            width: 20px;
            height: 20px;
            background: #e74c3c;
            border-radius: 50% 50% 50% 0;
            transform: rotate(-45deg);
            margin-right: 10px;
        }}
        .summary {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 15px;
            border-radius: 8px;
            margin-bottom: 10px;
        }}
        .summary h4 {{
            margin-bottom: 10px;
        }}
        .summary .grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 10px;
        }}
        .summary .item {{
            text-align: center;
        }}
        .summary .item .value {{
            font-size: 24px;
            font-weight: bold;
        }}
        .summary .item .label {{
            font-size: 12px;
            opacity: 0.9;
        }}
        #map {{
            flex: 1;
            height: 100%;
        }}
        .legend {{
            background: white;
            padding: 10px;
            border-radius: 5px;
            box-shadow: 0 2px 5px rgba(0,0,0,0.2);
        }}
        .legend h4 {{
            margin-bottom: 8px;
            font-size: 14px;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            margin-bottom: 5px;
            font-size: 12px;
        }}
        .legend-item .symbol {{
            width: 16px;
            height: 16px;
            margin-right: 8px;
            border-radius: 50%;
        }}
        .turbine-popup {{
            min-width: 200px;
        }}
        .turbine-popup h4 {{
            color: #333;
            margin-bottom: 8px;
            border-bottom: 1px solid #eee;
            padding-bottom: 5px;
        }}
        .turbine-popup .info {{
            font-size: 13px;
            color: #666;
        }}
        .turbine-popup .info div {{
            margin-bottom: 3px;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>🌬️ {title}</h1>
        <p>基于改进NSGA-II和GA-PSO算法的风电场选址与风机布局优化</p>
    </div>
    
    <div class="container">
        <div class="sidebar">
            <div class="panel">
                <div class="summary">
                    <h4>📊 总体统计</h4>
                    <div class="grid">
                        <div class="item">
                            <div class="value" id="total-capacity">--</div>
                            <div class="label">总装机容量(MW)</div>
                        </div>
                        <div class="item">
                            <div class="value" id="total-aep">--</div>
                            <div class="label">年发电量(GWh)</div>
                        </div>
                        <div class="item">
                            <div class="value" id="total-turbines">24</div>
                            <div class="label">风机总数(台)</div>
                        </div>
                        <div class="item">
                            <div class="value" id="avg-lcoe">--</div>
                            <div class="label">平均度电成本(元)</div>
                        </div>
                    </div>
                </div>
            </div>
            
            <div class="panel">
                <h3><span class="icon" style="background:#3498db">⚡</span>风电场</h3>
                <div id="farms-list"></div>
            </div>
            
            <div class="panel">
                <h3><span class="icon" style="background:#e74c3c">🔌</span>接入站</h3>
                <div id="substations-list"></div>
            </div>
        </div>
        
        <div id="map"></div>
    </div>

    <script>
        // 数据
        const farms = {farms_json};
        const turbines = {turbines_json};
        const substations = {substations_json};
        
        // 颜色配置
        const farmColors = ['#3498db', '#2ecc71', '#9b59b6'];
        
        // 初始化地图
        const map = L.map('map').setView([{center_lat}, {center_lon}], 10);
        
        // 添加底图
        L.tileLayer('https://webrd0{{s}}.is.autonavi.com/appmaptile?lang=zh_cn&size=1&scale=1&style=8&x={{x}}&y={{y}}&z={{z}}', {{
            subdomains: '1234',
            maxZoom: 18,
            attribution: ''
        }}).addTo(map);
        
        // 添加图例
        const legend = L.control({{position: 'bottomright'}});
        legend.onAdd = function(map) {{
            const div = L.DomUtil.create('div', 'legend');
            div.innerHTML = `
                <h4>图例</h4>
                <div class="legend-item"><div class="symbol" style="background:#3498db"></div>风电场1</div>
                <div class="legend-item"><div class="symbol" style="background:#2ecc71"></div>风电场2</div>
                <div class="legend-item"><div class="symbol" style="background:#9b59b6"></div>风电场3</div>
                <div class="legend-item"><div class="symbol" style="background:#e74c3c"></div>接入站</div>
                <div class="legend-item"><div class="symbol" style="background:#2c3e50"></div>风机</div>
            `;
            return div;
        }};
        legend.addTo(map);
        
        // 绘制风电场
        farms.forEach((farm, index) => {{
            const color = farmColors[index % farmColors.length];
            
            // 绘制边界矩形
            const bounds = [
                [farm.min_lat, farm.min_lon],
                [farm.max_lat, farm.max_lon]
            ];
            L.rectangle(bounds, {{
                color: color,
                weight: 2,
                fillColor: color,
                fillOpacity: 0.2
            }}).addTo(map).bindPopup(`
                <div class="turbine-popup">
                    <h4>风电场 ${{farm.id}}</h4>
                    <div class="info">
                        <div>📍 中心: (${{farm.center_lat.toFixed(5)}}°N, ${{farm.center_lon.toFixed(5)}}°E)</div>
                        <div>💨 平均风速: ${{farm.avg_wind_speed.toFixed(2)}} m/s</div>
                        <div>🔌 接入站: ${{farm.nearest_substation}} (${{farm.distance_to_substation.toFixed(1)}}km)</div>
                        <div>⭐ 综合评分: ${{farm.total_score.toFixed(2)}}</div>
                    </div>
                </div>
            `);
            
            // 绘制风机
            const farmTurbines = turbines[farm.id] || [];
            farmTurbines.forEach(t => {{
                L.circleMarker([t.latitude, t.longitude], {{
                    radius: 8,
                    color: '#2c3e50',
                    weight: 2,
                    fillColor: color,
                    fillOpacity: 0.8
                }}).addTo(map).bindPopup(`
                    <div class="turbine-popup">
                        <h4>风机 #${{t.id}} (风电场${{farm.id}})</h4>
                        <div class="info">
                            <div>📍 位置: (${{t.latitude.toFixed(5)}}°N, ${{t.longitude.toFixed(5)}}°E)</div>
                            <div>💨 有效风速: ${{t.effective_wind_speed.toFixed(2)}} m/s</div>
                            <div>⚡ 输出功率: ${{t.power_output.toFixed(0)}} kW</div>
                        </div>
                    </div>
                `);
            }});
            
            // 绘制到接入站的连线
            const nearestSub = substations.find(s => s.name === farm.nearest_substation);
            if (nearestSub) {{
                L.polyline([
                    [farm.center_lat, farm.center_lon],
                    [nearestSub.latitude, nearestSub.longitude]
                ], {{
                    color: color,
                    weight: 2,
                    dashArray: '5, 10',
                    opacity: 0.6
                }}).addTo(map);
            }}
        }});
        
        // 绘制接入站
        substations.forEach(s => {{
            const icon = L.divIcon({{
                className: 'custom-icon',
                html: `<div style="
                    width: 24px;
                    height: 24px;
                    background: #e74c3c;
                    border: 2px solid #c0392b;
                    border-radius: 50% 50% 50% 0;
                    transform: rotate(-45deg);
                "></div>`,
                iconSize: [24, 24],
                iconAnchor: [12, 24]
            }});
            
            L.marker([s.latitude, s.longitude], {{icon}}).addTo(map)
                .bindPopup(`
                    <div class="turbine-popup">
                        <h4>🔌 ${{s.name}}接入站</h4>
                        <div class="info">
                            <div>📍 位置: (${{s.latitude.toFixed(5)}}°N, ${{s.longitude.toFixed(5)}}°E)</div>
                        </div>
                    </div>
                `);
        }});
        
        // 填充侧边栏
        function renderSidebar() {{
            // 风电场列表
            const farmsList = document.getElementById('farms-list');
            let totalCapacity = 0, totalAep = 0, totalLcoe = 0;
            
            farms.forEach((farm, index) => {{
                const farmTurbines = turbines[farm.id] || [];
                const capacity = farmTurbines.reduce((sum, t) => sum + t.power_output, 0) / 1000;
                totalCapacity += capacity;
                
                // 简化计算年发电量
                const aep = capacity * 8760 * 0.45 / 1000; // 假设45%容量系数
                totalAep += aep;
                
                const lcoe = farm.lcoe || 0.26;
                totalLcoe += lcoe;
                
                farmsList.innerHTML += `
                    <div class="farm-card farm-${{farm.id}}" onclick="focusFarm(${{index}})">
                        <h4>🏭 风电场 ${{farm.id}}</h4>
                        <div class="stats">
                            <div class="stat">风速: <strong>${{farm.avg_wind_speed.toFixed(2)}} m/s</strong></div>
                            <div class="stat">风机: <strong>${{farmTurbines.length}} 台</strong></div>
                            <div class="stat">接入站: <strong>${{farm.nearest_substation}}</strong></div>
                            <div class="stat">距离: <strong>${{farm.distance_to_substation.toFixed(1)}} km</strong></div>
                        </div>
                    </div>
                `;
            }});
            
            // 更新总计
            document.getElementById('total-capacity').textContent = totalCapacity.toFixed(1);
            document.getElementById('total-aep').textContent = totalAep.toFixed(3);
            document.getElementById('avg-lcoe').textContent = (totalLcoe / farms.length).toFixed(4);
            
            // 接入站列表
            const substationsList = document.getElementById('substations-list');
            substations.forEach((s, index) => {{
                substationsList.innerHTML += `
                    <div class="substation-item" onclick="focusSubstation(${{index}})">
                        <div class="marker"></div>
                        <span>${{s.name}} (${{s.latitude.toFixed(2)}}°N, ${{s.longitude.toFixed(2)}}°E)</span>
                    </div>
                `;
            }});
        }}
        
        function focusFarm(index) {{
            const farm = farms[index];
            map.fitBounds([
                [farm.min_lat, farm.min_lon],
                [farm.max_lat, farm.max_lon]
            ], {{padding: [50, 50]}});
        }}
        
        function focusSubstation(index) {{
            const s = substations[index];
            map.setView([s.latitude, s.longitude], 12);
        }}
        
        renderSidebar();
        
        // 适应所有要素
        const allBounds = [];
        farms.forEach(f => {{
            allBounds.push([f.min_lat, f.min_lon]);
            allBounds.push([f.max_lat, f.max_lon]);
        }});
        substations.forEach(s => {{
            allBounds.push([s.latitude, s.longitude]);
        }});
        if (allBounds.length > 0) {{
            map.fitBounds(allBounds, {{padding: [50, 50]}});
        }}
    </script>
</body>
</html>
'''
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(html_content)
    
    return output_path


def create_visualization_from_results(result_dir: str) -> Dict[str, str]:
    """
    从结果目录创建可视化
    
    Args:
        result_dir: 结果目录路径
    
    Returns:
        生成的文件路径字典
    """
    result_path = Path(result_dir)
    output_files = {}
    
    # 读取风电场数据
    farms_file = result_path / 'selected_wind_farms.csv'
    if farms_file.exists():
        farms_df = pd.read_csv(farms_file)
        farms = farms_df.to_dict('records')
    else:
        print(f"警告: 找不到风电场数据文件 {farms_file}")
        return output_files
    
    # 读取风机数据（支持任意数量的风电场）
    turbines = {}
    for turbines_file in sorted(result_path.glob('farm_*_turbines.csv')):
        # farm_1_turbines.csv -> 1
        parts = turbines_file.stem.split('_')
        if len(parts) >= 2 and parts[1].isdigit():
            farm_idx = int(parts[1])
            df = pd.read_csv(turbines_file)
            turbines[farm_idx] = df.to_dict('records')
    
    # 接入站数据
    substations = [
        {"name": "兴盛", "latitude": 36.58406, "longitude": 112.20197},
        {"name": "沁州", "latitude": 36.75887, "longitude": 112.70548},
        {"name": "侯堡", "latitude": 36.43694, "longitude": 112.97835},
        {"name": "东鸣", "latitude": 36.26130, "longitude": 112.89804},
        {"name": "长治西", "latitude": 36.25609, "longitude": 113.07151},
        {"name": "潞城", "latitude": 36.44854, "longitude": 113.20881},
        {"name": "大堡头", "latitude": 36.05872, "longitude": 112.93697},
    ]
    
    # 准备数据格式
    farms_for_map = []
    for farm in farms:
        # 找到最近接入站的坐标
        nearest_sub = next((s for s in substations if s['name'] == farm.get('nearest_substation', '')), None)
        
        farms_for_map.append({
            'id': farm.get('id', 0),
            'center_lat': farm.get('center_lat', 0),
            'center_lon': farm.get('center_lon', 0),
            'min_lat': farm.get('min_lat', 0),
            'max_lat': farm.get('max_lat', 0),
            'min_lon': farm.get('min_lon', 0),
            'max_lon': farm.get('max_lon', 0),
            'avg_wind_speed': farm.get('avg_wind_speed', 0),
            'nearest_substation': farm.get('nearest_substation', ''),
            'distance_to_substation': farm.get('avg_distance', 0),
            'total_score': farm.get('total_score', 0),
            'nearest_substation_lat': nearest_sub['latitude'] if nearest_sub else 0,
            'nearest_substation_lon': nearest_sub['longitude'] if nearest_sub else 0,
            'lcoe': 0.26  # 默认值
        })
    
    # 准备风机数据格式
    turbines_for_map = {}
    for farm_id, turb_list in turbines.items():
        turbines_for_map[farm_id] = [
            {
                'id': t.get('turbine_id', 0),
                'latitude': t.get('latitude', 0),
                'longitude': t.get('longitude', 0),
                'effective_wind_speed': t.get('effective_wind_speed', 0),
                'power_output': t.get('power_output_kw', 0)
            }
            for t in turb_list
        ]
    
    # 生成HTML地图
    html_path = result_path / 'visualization.html'
    generate_html_map(
        farms_for_map,
        turbines_for_map,
        substations,
        str(html_path)
    )
    output_files['html_map'] = str(html_path)
    print(f"已生成交互式地图: {html_path}")
    
    # 生成统计图表
    if HAS_MATPLOTLIB:
        visualizer = WindFarmVisualizer(str(result_path))
        
        # 准备统计数据
        farms_data = []
        for farm in farms:
            farm_id = farm.get('id', 0)
            turb_list = turbines.get(farm_id, [])
            capacity = sum(t.get('power_output_kw', 0) for t in turb_list) / 1000
            aep = capacity * 8760 * 0.45 / 1000
            
            farms_data.append({
                'id': farm_id,
                'avg_wind_speed': farm.get('avg_wind_speed', 0),
                'capacity_mw': capacity,
                'annual_energy_gwh': aep,
                'lcoe': 0.26
            })
        
        # 生成统计图
        stats_path = visualizer.plot_statistics(farms_data)
        if stats_path:
            output_files['statistics'] = stats_path
            print(f"已生成统计图表: {stats_path}")
        
        # 生成总览图
        overview_path = visualizer.plot_all_farms_overview(farms_for_map, substations)
        if overview_path:
            output_files['overview'] = overview_path
            print(f"已生成总览图: {overview_path}")
    
    return output_files


if __name__ == "__main__":
    # 测试
    import sys
    
    if len(sys.argv) > 1:
        result_dir = sys.argv[1]
    else:
        # 默认使用最新的结果目录
        result_dir = "outputs/run_20260204_172049"
    
    create_visualization_from_results(result_dir)
