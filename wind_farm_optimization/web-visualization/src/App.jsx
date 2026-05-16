import React from 'react'
import { BrowserRouter, Routes, Route, NavLink, Navigate, useNavigate, useLocation } from 'react-router-dom'
import { Layout, Menu, Button, Space } from 'antd'
import MapPage from './pages/MapPage'
import TablePage from './pages/TablePage'
import QinshuiMapPage from './pages/QinshuiMapPage'
import QinshuiTablePage from './pages/QinshuiTablePage'
import HomePage from './pages/HomePage'
import { UserScenarioProvider } from './context/UserScenarioContext'
import { QinshuiScenarioProvider } from './context/QinshuiScenarioContext'
import './styles/layout.scss'

const { Header, Sider, Content } = Layout

function RegionHeader({ title, currentRegion }) {
  const navigate = useNavigate()
  const location = useLocation()

  const getSelectedKey = () => {
    if (currentRegion === 'changzhi') {
      return location.pathname.includes('/table') ? 'table' : 'map'
    }
    return location.pathname.includes('/table') ? 'qinshui-table' : 'qinshui-map'
  }

  return (
    <Header style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
        <div className="header-title">{title}</div>
        <span style={{ color: '#8c8c8c', fontSize: 13 }}>
          基于改进NSGA-II和GA-PSO算法
        </span>
      </div>
      <Space>
        <Button
          type={currentRegion === 'changzhi' ? 'primary' : 'default'}
          size="small"
          onClick={() => navigate('/changzhi/')}
        >
          长治市
        </Button>
        <Button
          type={currentRegion === 'qinshui' ? 'primary' : 'default'}
          size="small"
          onClick={() => navigate('/qinshui/')}
        >
          沁水县
        </Button>
      </Space>
    </Header>
  )
}

function ChangzhiApp() {
  const location = useLocation()

  const selectedKey = location.pathname.includes('/table') ? 'table' : 'map'

  return (
    <UserScenarioProvider>
      <Layout className="layout">
        <RegionHeader title="长治地区风电场选址与布局优化" currentRegion="changzhi" />
        <Layout>
          <Sider width={180} theme="light">
            <Menu
              mode="inline"
              selectedKeys={[selectedKey]}
              style={{ height: '100%' }}
              items={[
                {
                  key: 'map',
                  label: <NavLink to="/changzhi/">地图展示</NavLink>
                },
                {
                  key: 'table',
                  label: <NavLink to="/changzhi/table">数据表格</NavLink>
                }
              ]}
            />
          </Sider>
          <Content>
            <Routes>
              <Route path="/" element={<MapPage />} />
              <Route path="/table" element={<TablePage />} />
            </Routes>
          </Content>
        </Layout>
      </Layout>
    </UserScenarioProvider>
  )
}

function QinshuiApp() {
  const location = useLocation()

  const selectedKey = location.pathname.includes('/table') ? 'qinshui-table' : 'qinshui-map'

  return (
    <QinshuiScenarioProvider>
      <Layout className="layout">
        <RegionHeader title="沁水县风电场选址与布局优化" currentRegion="qinshui" />
        <Layout>
          <Sider width={180} theme="light">
            <Menu
              mode="inline"
              selectedKeys={[selectedKey]}
              style={{ height: '100%' }}
              items={[
                {
                  key: 'qinshui-map',
                  label: <NavLink to="/qinshui/">地图展示</NavLink>
                },
                {
                  key: 'qinshui-table',
                  label: <NavLink to="/qinshui/table">数据表格</NavLink>
                }
              ]}
            />
          </Sider>
          <Content>
            <Routes>
              <Route path="/" element={<QinshuiMapPage />} />
              <Route path="/table" element={<QinshuiTablePage />} />
            </Routes>
          </Content>
        </Layout>
      </Layout>
    </QinshuiScenarioProvider>
  )
}

function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/changzhi/*" element={<ChangzhiApp />} />
        <Route path="/qinshui/*" element={<QinshuiApp />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  )
}

export default App
