#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
name="ollama-evaluation-$(date +%s)-$$"
trap 'docker rm -fv "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" -p 127.0.0.1::11434 -e OLLAMA_NO_CLOUD=1 ollama/ollama:0.40.18 >/dev/null
endpoint="http://$(docker port "$name" 11434/tcp)"
[[ $endpoint == http://127.0.0.1:* ]] || exit 2
for _ in $(seq 1 60); do if curl -fsS "$endpoint/api/version" >/dev/null 2>&1; then break; fi; sleep 1; done
curl -fsS "$endpoint/api/version" >/dev/null
docker exec "$name" ollama pull qwen2.5:0.5b
python3 -W error -m unittest -v
python3 evaluate.py --ollama-url "$endpoint"
