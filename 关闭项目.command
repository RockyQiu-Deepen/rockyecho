#!/bin/bash
set -u

echo "Stopping Shenxiu Music UI..."
echo "================================================="

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" >/dev/null 2>&1 && pwd )"
RUNTIME_DIR="$DIR/.runtime"
PID_FILE="$RUNTIME_DIR/shenxiu-music-ui.pids"
FRONT_PORT=5173
BACK_PORT=8000
STOPPED=0

unload_agent() {
    local LABEL="$1"
    local PLIST="$2"
    if launchctl print "gui/$(id -u)/$LABEL" >/dev/null 2>&1; then
        echo "-> 停止后台任务 $LABEL"
        launchctl bootout "gui/$(id -u)" "$PLIST" 2>/dev/null || true
        STOPPED=1
    fi
}

kill_pid() {
    local PID="$1"
    local NAME="$2"
    if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
        echo "-> 停止 $NAME (PID: $PID)"
        kill "$PID" 2>/dev/null || true
        STOPPED=1
    fi
}

kill_port() {
    local PORT="$1"
    local NAME="$2"
    local PIDS
    PIDS="$(lsof -ti tcp:"$PORT" 2>/dev/null || true)"
    if [ -n "$PIDS" ]; then
        echo "-> 清理 $NAME 端口 $PORT"
        kill $PIDS 2>/dev/null || true
        STOPPED=1
    fi
}

if [ -f "$PID_FILE" ]; then
    source "$PID_FILE" 2>/dev/null || true
    FRONT_PORT="${FRONT_PORT:-5173}"
    BACK_PORT="${BACK_PORT:-8000}"
    kill_pid "${FRONT_PID:-}" "前端服务"
    kill_pid "${BACK_PID:-}" "后端服务"
    rm -f "$PID_FILE"
fi

unload_agent "com.rocky.shenxiu.music.backend" "$HOME/Library/LaunchAgents/com.rocky.shenxiu.music.backend.plist"
unload_agent "com.rocky.shenxiu.music.frontend" "$HOME/Library/LaunchAgents/com.rocky.shenxiu.music.frontend.plist"

kill_port "$FRONT_PORT" "前端服务"
kill_port "$BACK_PORT" "后端服务"

if [ "$STOPPED" -eq 0 ]; then
    echo "未发现正在运行的 Shenxiu Music UI 服务。"
else
    echo "服务已关闭。"
fi

echo "================================================="
read -n 1 -s -r -p "按任意键关闭窗口..."
