import React from 'react'
import ReactDOM from 'react-dom/client'
import { ConfigProvider } from 'antd'
import zhCN from 'antd/locale/zh_CN'
import App from './App'
import './styles/global.scss'

const theme = {
  token: {
    colorPrimary: '#52c41a',
    borderRadius: 6,
  }
}

ReactDOM.createRoot(document.getElementById('root')).render(
  <ConfigProvider locale={zhCN} theme={theme}>
    <App />
  </ConfigProvider>
)
