#!/bin/bash
set -u

echo "Starting Shenxiu Music Admin..."
echo "================================================="

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
RUNTIME_DIR="$DIR/.runtime"
PID_FILE="$RUNTIME_DIR/shenxiu-music-ui.pids"
FRONT_LOG="$RUNTIME_DIR/frontend.log"
BACK_LOG="$RUNTIME_DIR/backend.log"
FRONT_PORT=5173
BACK_PORT=8000
ADMIN_URL="http://127.0.0.1:$FRONT_PORT/#/systemAdmin"

mkdir -p "$RUNTIME_DIR"

is_running() {
    [ -f "$PID_FILE" ] || return 1
    source "$PID_FILE" 2>/dev/null || true
    kill -0 "${FRONT_PID:-}" 2>/dev/null && kill -0 "${BACK_PID:-}" 2>/dev/null
}

if is_running; then
    echo "服务已在运行，正在打开管理系统..."
    open "$ADMIN_URL"
    echo "管理系统：$ADMIN_URL"
    echo "================================================="
    read -n 1 -s -r -p "按任意键关闭窗口..."
    exit 0
fi

rm -f "$PID_FILE"

echo "-> 启动后端服务 (Django runserver 127.0.0.1:$BACK_PORT)..."
cd "$DIR/server" || exit 1
if [ -x "venv/bin/python" ]; then
    PYTHON_BIN="$DIR/server/venv/bin/python"
else
    PYTHON_BIN="$(command -v python3 || command -v python)"
fi
nohup "$PYTHON_BIN" manage.py runserver "127.0.0.1:$BACK_PORT" > "$BACK_LOG" 2>&1 &
BACK_PID=$!

echo "-> 启动前端应用 (Vite 127.0.0.1:$FRONT_PORT)..."
cd "$DIR" || exit 1
nohup npm run dev -- --host 127.0.0.1 --port "$FRONT_PORT" > "$FRONT_LOG" 2>&1 &
FRONT_PID=$!

cat > "$PID_FILE" <<EOF
FRONT_PID=$FRONT_PID
BACK_PID=$BACK_PID
FRONT_PORT=$FRONT_PORT
BACK_PORT=$BACK_PORT
EOF

sleep 3
open "$ADMIN_URL"

echo "================================================="
echo "管理系统已启动"
echo "管理系统：$ADMIN_URL"
echo "前端日志：$FRONT_LOG"
echo "后端日志：$BACK_LOG"
echo "需要关闭时，请双击：$DIR/关闭项目.command"
echo "================================================="
read -n 1 -s -r -p "按任意键关闭窗口..."
