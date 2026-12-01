#!/usr/bin/env bash
set -e

cd "$(dirname "$0")"

echo "🚀 Starting FACT Live Engine (Lane 2)..."

# Clean up any old process on port 8000
lsof -ti:8000 | xargs kill -9 2>/dev/null || true

# Start FastAPI (uvicorn) in background
uv run uvicorn src.api.app:app --host 127.0.0.1 --port 8000 --reload > /tmp/fact_uvicorn.log 2>&1 &
UVICORN_PID=$!

# Wait for uvicorn to become healthy
for i in {1..15}; do
  if curl -s http://127.0.0.1:8000/api/v1/health >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

# Start Cloudflare Tunnel in background and capture its URL
rm -f /tmp/fact_cloudflared.log
cloudflared tunnel --url http://127.0.0.1:8000 > /tmp/fact_cloudflared.log 2>&1 &
CF_PID=$!

TUNNEL_URL=""
for i in {1..20}; do
  TUNNEL_URL=$(grep -Eo 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' /tmp/fact_cloudflared.log | head -n 1 || true)
  if [ -n "$TUNNEL_URL" ]; then
    break
  fi
  sleep 1
done

if [ -z "$TUNNEL_URL" ]; then
  echo "❌ Failed to get Cloudflare Tunnel URL. Check /tmp/fact_cloudflared.log"
  kill $UVICORN_PID $CF_PID 2>/dev/null || true
  exit 1
fi

# Register the live URL in Supabase so Vercel auto-discovers it
uv run python -c "
from sqlalchemy import text
from src.db.session import engine
with engine.begin() as conn:
    conn.execute(text('''
        INSERT INTO public.engine_status (id, lane2_url, updated_at)
        VALUES (1, :url, now())
        ON CONFLICT (id) DO UPDATE SET lane2_url = EXCLUDED.lane2_url, updated_at = now()
    '''), {'url': '$TUNNEL_URL'})
print('✅ Registered in Supabase:', '$TUNNEL_URL')
"

echo ""
echo "🟢 FACT Engine Online!"
echo "   Local:   http://127.0.0.1:8000"
echo "   Tunnel:  $TUNNEL_URL"
echo "   Public:  https://fact-five.vercel.app/dashboard"
echo ""
echo "Press Ctrl+C to stop both uvicorn and cloudflared."

trap "echo '🛑 Stopping FACT Engine...'; kill $UVICORN_PID $CF_PID 2>/dev/null || true; exit 0" INT TERM
wait
