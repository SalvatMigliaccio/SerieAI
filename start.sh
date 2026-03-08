#!/usr/bin/env bash
# Avvia SerieAI con rebuild pulito (obbligatorio dopo aggiornamenti)
set -e

echo "► Stop eventuali container precedenti..."
docker compose down --remove-orphans 2>/dev/null || true

echo "► Rebuild senza cache..."
docker compose build --no-cache

echo "► Avvio..."
docker compose up -d

echo ""
echo "✓ SerieAI avviato!"
echo "  Frontend:  http://localhost:3000"
echo "  Backend:   http://localhost:8000/docs"
echo "  Logs:      docker compose logs -f"
echo "  Stop:      docker compose down"
