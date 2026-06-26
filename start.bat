@echo off
chcp 65001 >nul
cd /d "C:\Users\李\car-insurance-compare"

echo 🚀 正在启动车险对比工具...

:: 检查端口是否已被占用
netstat -ano | findstr ":3000" | findstr "LISTENING" >nul
if %errorlevel%==0 (
    echo ✅ 服务器已在运行
) else (
    start /b "" cmd /c "uv run uvicorn app.main:app --port 3000 >nul 2>&1"
    :: 等待服务器启动
    timeout /t 3 /nobreak >nul
)

:: 打开浏览器
start "" "http://localhost:3000/recommend"
echo ✅ 浏览器已打开，访问 http://localhost:3000/
pause
