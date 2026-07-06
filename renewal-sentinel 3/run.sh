#!/bin/bash

# Port declarations
BACKEND_PORT=8000
FRONTEND_PORT=5173

echo "=============================================="
# Outfit style title
echo "   RENEWAL SENTINEL - RUNTIME LAUNCHER        "
echo "=============================================="

# Stop background processes on exit
trap cleanup EXIT
cleanup() {
  echo ""
  echo "Shutting down servers..."
  if [ ! -z "$BACKEND_PID" ]; then
    kill $BACKEND_PID 2>/dev/null
  fi
  if [ ! -z "$FRONTEND_PID" ]; then
    kill $FRONTEND_PID 2>/dev/null
  fi
  echo "Sentinel offline."
}

# Start Backend
echo "Launching FastAPI backend..."
backend/venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port $BACKEND_PORT &
BACKEND_PID=$!

# Start Frontend
echo "Launching React Vite frontend..."
npm run dev --prefix frontend -- --host 127.0.0.1 --port $FRONTEND_PORT &
FRONTEND_PID=$!

echo ""
echo "=============================================="
echo "   Sentinel is running and active!"
echo "   - Dashboard: http://127.0.0.1:$FRONTEND_PORT"
echo "   - API Docs:  http://127.0.0.1:$BACKEND_PORT/docs"
echo "=============================================="
echo "Press Ctrl+C to terminate services."

# Keep active
wait
