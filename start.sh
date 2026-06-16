#!/bin/bash
# KSP Crime Analytics Platform — One-Command Startup

set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "╔═══════════════════════════════════════════════════════╗"
echo "║    KSP Crime Intelligence Platform — Startup          ║"
echo "║    Karnataka State Police · AI-Powered Analytics      ║"
echo "╚═══════════════════════════════════════════════════════╝"
echo ""

# Check venv
if [ ! -d "venv" ]; then
  echo "📦 Creating Python virtual environment..."
  python3 -m venv venv
  source venv/bin/activate
  pip install -r backend/requirements.txt
else
  source venv/bin/activate
fi

# Check if data exists
if [ ! -f "data/firs.csv" ]; then
  echo "📊 Generating synthetic crime data..."
  python3 data/generate_synthetic_data.py
fi

if [ ! -f "data/crime.db" ]; then
  echo "🗄️  Seeding database and building vector index..."
  python3 data/seed_db.py
fi

# Start backend in background
echo ""
echo "🚀 Starting FastAPI backend on http://localhost:8000 ..."
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
echo "   Backend PID: $BACKEND_PID"

# Wait for backend to be ready
echo "⏳ Waiting for backend to be ready..."
for i in {1..20}; do
  if curl -s http://localhost:8000/health > /dev/null 2>&1; then
    echo "✅ Backend is ready!"
    break
  fi
  sleep 1
done

# Start frontend
echo ""
echo "🎨 Starting Next.js frontend on http://localhost:3000 ..."
cd frontend
npm run dev &
FRONTEND_PID=$!
cd ..

echo ""
echo "╔═══════════════════════════════════════════════════════╗"
echo "║  ✅ KSP Platform is RUNNING                           ║"
echo "║                                                        ║"
echo "║  Frontend:  http://localhost:3000                      ║"
echo "║  Backend:   http://localhost:8000                      ║"
echo "║  API Docs:  http://localhost:8000/docs                 ║"
echo "║                                                        ║"
echo "║  Demo Queries to try:                                  ║"
echo "║  1. Who are the repeat offenders near Whitefield?     ║"
echo "║  2. ವೈಟ್‌ಫೀಲ್ಡ್ ಬಳಿ ಅಪರಾಧಿಗಳು ಯಾರು?          ║"
echo "║  3. Show me their FIR history (follow-up)             ║"
echo "║                                                        ║"
echo "║  Press Ctrl+C to stop all services                    ║"
echo "╚═══════════════════════════════════════════════════════╝"

# Keep running, cleanup on exit
cleanup() {
  echo ""
  echo "🛑 Stopping KSP Platform..."
  kill $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
  echo "Done."
}
trap cleanup EXIT INT TERM
wait
