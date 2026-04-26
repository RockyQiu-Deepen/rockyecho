#!/bin/bash
echo "Starting Shenxiu Music UI Full Stack Project..."
echo "================================================="

# 获取当前脚本所在目录
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"

# 退出时清理后台进程
function cleanup() {
    echo ""
    echo "Stopping servers... (停止服务中...)"
    kill $FRONT_PID $BACK_PID 2>/dev/null
    exit
}

trap cleanup SIGINT SIGTERM SIGHUP EXIT

# 启动前端
echo "-> 启动前端应用 (npm run dev)..."
cd "$DIR"
npm run dev &
FRONT_PID=$!

# 启动后端 (Django)
echo "-> 启动后端服务 (Django runserver)..."
cd "$DIR/server"
if [ -d "venv" ]; then
    source venv/bin/activate
fi
python manage.py runserver &
BACK_PID=$!

echo "================================================="
echo "★ 服务已启动！"
echo "★ 请保持此窗口打开。如果需要停止服务，请按 Ctrl+C 或直接关闭此窗口"
echo "★ 日志输出如下："
echo "================================================="

# 等待后台进程
wait $FRONT_PID
wait $BACK_PID
