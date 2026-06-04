#!/usr/bin/env bash
# Lance l'engine ClickGenerator + le dashboard web.
#   ./run-dashboard.sh            -> choisit automatiquement un port libre
#   PORT=9000 ./run-dashboard.sh  -> force un port précis
set -e
cd "$(dirname "$0")"

if [ ! -d venv ]; then
  echo "▶ Création du venv (python3.13)…"
  python3.13 -m venv venv
  ./venv/bin/pip install -q -r requirements.txt
  ./venv/bin/python -m playwright install chromium
fi

source venv/bin/activate

# Choix du port : PORT impose, sinon premier port libre parmi une liste
# (on evite 8000, souvent pris par un tunnel SSH / autre service).
PORT="$(python - "${PORT:-}" <<'PY'
import socket, sys
forced = sys.argv[1].strip()
def free(p):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", int(p))); return True
    except OSError:
        return False
    finally:
        s.close()
if forced:
    print(forced if free(forced) else f"BUSY:{forced}"); raise SystemExit
for p in (8200, 8300, 8400, 8500, 8088, 8090):
    if free(p):
        print(p); break
else:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1]); s.close()
PY
)"

if [[ "$PORT" == BUSY:* ]]; then
  echo "✋ Le port ${PORT#BUSY:} est déjà occupé. Choisis-en un autre : PORT=9001 ./run-dashboard.sh"
  exit 1
fi

echo "▶ Dashboard ClickGenerator : http://localhost:${PORT}"
exec uvicorn app.main:app --host 127.0.0.1 --port "${PORT}"
