#!/bin/bash
set -u

echo "Starting Shenxiu Music UI..."
echo "================================================="

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
RUNTIME_DIR="$DIR/.runtime"
PID_FILE="$RUNTIME_DIR/shenxiu-music-ui.pids"
FRONT_LOG="$RUNTIME_DIR/frontend.log"
BACK_LOG="$RUNTIME_DIR/backend.log"
FRONT_PORT=5173
BACK_PORT=8000

mkdir -p "$RUNTIME_DIR"

kill_pid() {
    local PID="$1"
    local NAME="$2"
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        echo "-> 停止 $NAME (PID: $PID)"
        kill "$PID" 2>/dev/null || true
    fi
}

cleanup() {
    echo ""
    echo "Stopping Shenxiu Music UI..."
    kill_pid "${FRONT_PID:-}" "前端服务"
    kill_pid "${BACK_PID:-}" "后端服务"
    rm -f "$PID_FILE"
}

if [ -f "$PID_FILE" ]; then
    source "$PID_FILE" 2>/dev/null || true
    if kill -0 "${FRONT_PID:-}" 2>/dev/null || kill -0 "${BACK_PID:-}" 2>/dev/null; then
        echo "已有服务正在运行。如需重启，请先双击 关闭项目.command。"
        echo "前端：http://127.0.0.1:$FRONT_PORT"
        echo "后端：http://127.0.0.1:$BACK_PORT"
        echo "================================================="
        read -n 1 -s -r -p "按任意键关闭窗口..."
        exit 0
    fi
    rm -f "$PID_FILE"
fi

trap 'cleanup; exit 0' SIGINT SIGTERM SIGHUP

echo "-> 启动后端服务 (Django runserver 127.0.0.1:$BACK_PORT)..."
cd "$DIR/server" || exit 1
if [ -x "venv/bin/python" ]; then
    PYTHON_BIN="$DIR/server/venv/bin/python"
else
    PYTHON_BIN="$(command -v python3 || command -v python)"
fi
"$PYTHON_BIN" manage.py runserver "127.0.0.1:$BACK_PORT" > "$BACK_LOG" 2>&1 &
BACK_PID=$!

echo "-> 启动前端应用 (Vite 127.0.0.1:$FRONT_PORT)..."
cd "$DIR" || exit 1
npm run dev -- --host 127.0.0.1 --port "$FRONT_PORT" > "$FRONT_LOG" 2>&1 &
FRONT_PID=$!

cat > "$PID_FILE" <<EOF
FRONT_PID=$FRONT_PID
BACK_PID=$BACK_PID
FRONT_PORT=$FRONT_PORT
BACK_PORT=$BACK_PORT
EOF

echo "================================================="
echo "服务已启动"
echo "前端：http://127.0.0.1:$FRONT_PORT"
echo "后端：http://127.0.0.1:$BACK_PORT"
echo "前端日志：$FRONT_LOG"
echo "后端日志：$BACK_LOG"
echo "需要关闭时，请双击：$DIR/关闭项目.command"
echo "也可以在此窗口按 Ctrl+C 停止服务。"
echo "================================================="

wait "$FRONT_PID" "$BACK_PID"
cleanup
