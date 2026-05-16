# 风电场可视化系统

长治地区风电场选址与布局优化可视化系统，使用 React + Ant Design + Leaflet 构建。

## 快速启动

### 1. 安装依赖

```bash
npm install
```

### 2. 开发模式

```bash
npm run dev
```

访问 http://localhost:3000

### 3. 生产部署

```bash
# 构建
npm run build

# 启动服务器
npm run server
```

访问 http://localhost:3001

## 使用 ngrok 内网穿透

### 安装 ngrok

1. 访问 https://ngrok.com/download
2. 下载并安装 ngrok
3. 注册账号并获取 authtoken
4. 配置 authtoken:
   ```bash
   ngrok config add-authtoken <your-token>
   ```

### 启动穿透

```bash
# 先启动服务器
npm run server

# 另开终端，启动 ngrok
ngrok http 3001
```

ngrok 会生成一个公网地址，如 `https://xxxx.ngrok.io`，分享此地址即可外网访问。

## 功能说明

### 地图页面
- 显示3个风电场位置和24台风机坐标
- 显示7个电网接入站
- 图层控制：可切换显示长治市范围、可选区域范围、风电场、风机、接入站、连接线
- 点击卡片可定位到对应位置

### 数据表格页面
- 结果汇总：风电场整体数据
- 风机坐标：24台风机详细坐标
- 接入站：7个接入站位置
- 实验参数：完整的实验配置参数

## 技术栈

- React 18
- React Router 6
- Ant Design 5
- Leaflet
- Sass
- Express
- Vite

## 目录结构

```
web-visualization/
├── src/
│   ├── pages/
│   │   ├── MapPage.jsx      # 地图页面
│   │   └── TablePage.jsx    # 表格页面
│   ├── styles/
│   │   ├── variables.scss   # 样式变量
│   │   ├── global.scss      # 全局样式
│   │   ├── layout.scss      # 布局样式
│   │   ├── map.scss         # 地图样式
│   │   └── table.scss       # 表格样式
│   ├── data.js              # 数据文件
│   ├── App.jsx              # 根组件
│   └── main.jsx             # 入口文件
├── server/
│   └── index.js             # Express 服务器
├── package.json
└── vite.config.js
```
