#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PID_DIR="$ROOT/.pids"
mkdir -p "$PID_DIR"
LOGS_DIR="$ROOT/data/logs"
mkdir -p "$LOGS_DIR"

cleanup() {
    echo ""
    echo "Shutting down all services..."
    for pidfile in "$PID_DIR"/*.pid; do
        if [ -f "$pidfile" ]; then
            pid=$(cat "$pidfile")
            svc=$(basename "$pidfile" .pid)
            echo "  Stopping $svc (PID $pid)..."
            kill "$pid" 2>/dev/null || true
            rm -f "$pidfile"
        fi
    done
    echo "All services stopped."
}
trap cleanup EXIT INT TERM

VENV_PYTHON="$ROOT/.venv/bin/python"

# ---- 1. FAISS Index Server ----
echo "[1/2] Starting FAISS Index Server on :8765..."
$VENV_PYTHON -m src.vector.index_server \
    > "$LOGS_DIR/index-server.log" 2>&1 &
echo $! > "$PID_DIR/index-server.pid"

# Wait for it to be ready
for i in $(seq 1 20); do
    if curl -sf http://127.0.0.1:8765/health > /dev/null 2>&1; then
        echo "       FAISS index server ready."
        break
    fi
    sleep 0.5
done

if ! curl -sf http://127.0.0.1:8765/health > /dev/null 2>&1; then
    echo "       WARNING: Index server not responding — dashboard will use fallback."
fi

# ---- 2. Streamlit Dashboard ----
echo "[2/2] Starting Streamlit dashboard on http://localhost:8501 ..."
$VENV_PYTHON -m streamlit run src/output/dashboard.py \
    --server.port 8501 \
    --server.headless true \
    --browser.gatherUsageStats false \
    > "$LOGS_DIR/dashboard.log" 2>&1 &
echo $! > "$PID_DIR/dashboard.pid"

echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Edge Margin Optimizer — All Systems Up"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "  Dashboard:  http://localhost:8501"
echo "  FAISS API:  http://127.0.0.1:8765"
echo "  Logs:       $LOGS_DIR"
echo ""
echo "  Press Ctrl+C to stop all services."
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Block until Ctrl+C
wait
