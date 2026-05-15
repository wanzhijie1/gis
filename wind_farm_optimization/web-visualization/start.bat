@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ============================================
echo   风电场可视化系统启动脚本
echo ============================================
echo.

if not exist "node_modules" (
    echo 正在安装依赖...
    call npm install
    echo.
)

echo 正在构建项目...
call npm run build

echo.
echo 启动服务器...
echo.
node server/index.js
