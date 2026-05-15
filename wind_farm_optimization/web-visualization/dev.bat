@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   风电场可视化系统 - 开发模式
echo ============================================
echo.

if not exist "node_modules" (
    echo 正在安装依赖...
    call npm install
    echo.
)

echo 启动开发服务器...
echo 访问地址: http://localhost:3000
echo.
call npm run dev
