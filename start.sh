#!/bin/bash

PID_FILE=".server.pid"
LOG_FILE="server.log"
PORT=8887

start_server() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p "$PID" > /dev/null 2>&1; then
            echo "Server already running (PID: $PID)"
            return 1
        fi
    fi
    
    echo "Starting Facebook Scraper API server..."
    .venv/bin/python -m uvicorn api.main:app --host 0.0.0.0 --port $PORT --reload > "$LOG_FILE" 2>&1 &
    echo $! > "$PID_FILE"
    echo "Server started (PID: $(cat $PID_FILE))"
    echo "Logs: tail -f $LOG_FILE"
    echo "Health: curl http://localhost:$PORT/health"
}

stop_server() {
    if [ ! -f "$PID_FILE" ]; then
        echo "Server not running (no PID file)"
        return 1
    fi
    
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo "Stopping server (PID: $PID)..."
        kill "$PID"
        rm "$PID_FILE"
        echo "Server stopped"
    else
        echo "Server not running (stale PID file)"
        rm "$PID_FILE"
    fi
}

restart_server() {
    echo "Restarting server..."
    stop_server
    sleep 2
    start_server
}

status_server() {
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if ps -p "$PID" > /dev/null 2>&1; then
            echo "Server running (PID: $PID)"
            return 0
        else
            echo "Server not running (stale PID file)"
            return 1
        fi
    else
        echo "Server not running"
        return 1
    fi
}

case "${1:-start}" in
    start)
        start_server
        ;;
    stop)
        stop_server
        ;;
    restart)
        restart_server
        ;;
    status)
        status_server
        ;;
    *)
        echo "Usage: $0 {start|stop|restart|status}"
        exit 1
        ;;
esac
