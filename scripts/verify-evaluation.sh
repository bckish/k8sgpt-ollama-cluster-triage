#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ -z ${DOCKER_HOST:-} || $DOCKER_HOST == unix://* ]]
[[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') == unix://* ]]
name="ollama-evaluation-$(date +%s)-$$"
trap 'docker rm -fv "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" -p 127.0.0.1::11434 -e OLLAMA_NO_CLOUD=1 ollama/ollama:0.40.18 >/dev/null
endpoint="http://$(docker port "$name" 11434/tcp)"
[[ $endpoint == http://127.0.0.1:* ]] || exit 2
for _ in $(seq 1 60); do if curl -fsS "$endpoint/api/version" >/dev/null 2>&1; then break; fi; sleep 1; done
curl -fsS "$endpoint/api/version" >/dev/null
pulled=false
for attempt in 1 2 3; do
  if docker exec "$name" ollama pull qwen2.5:0.5b >/dev/null 2>&1; then pulled=true; break; fi
  echo "Local model download attempt $attempt failed; retrying public model download" >&2
  sleep 2
done
[[ $pulled == true ]] || { echo 'Public model download unavailable' >&2; exit 1; }
python3 -W error -m unittest -v
python3 evaluate.py --ollama-url "$endpoint"
python3 prompt_review.py --ollama-url "$endpoint"
