import React from 'react'
import { Link } from 'react-router-dom'

function HomePage() {
  return (
    <div style={{
      display: 'flex',
      flexDirection: 'column',
      alignItems: 'center',
      justifyContent: 'center',
      height: '100vh',
      gap: 24
    }}>
      <h2 style={{ marginBottom: 16 }}>请选择地区</h2>
      <Link to="/changzhi/" style={{ fontSize: 18 }}>长治市</Link>
      <Link to="/qinshui/" style={{ fontSize: 18 }}>沁水县</Link>
    </div>
  )
}

export default HomePage
