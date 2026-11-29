#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: bash scripts/verify-local-ai.sh LOCAL_KIND_KUBECONFIG' >&2; exit 2; }
cfg=$1
context=$(kubectl --kubeconfig "$cfg" config current-context)
server=$(kubectl --kubeconfig "$cfg" config view --minify -o jsonpath='{.clusters[0].cluster.server}')
[[ $context == kind-* && $server == https://127.0.0.1:* ]] || { echo 'Use disposable local Kind only' >&2; exit 2; }
root="$(mktemp -d)"
ns="ai-triage-$(date +%s)-$$"
name="$ns-ollama"
k(){ kubectl --kubeconfig "$cfg" "$@"; }
cleanup(){ docker rm -fv "$name" >/dev/null 2>&1 || true; k delete namespace "$ns" --wait=false >/dev/null 2>&1 || true; rm -f "$root/config.yaml" "$root/result.json"; rmdir "$root" 2>/dev/null || true; }
trap cleanup EXIT
k create namespace "$ns"
k -n "$ns" run synthetic-pending --image=busybox:1.37 --restart=Never --overrides='{"spec":{"nodeSelector":{"portfolio.example/never":"true"}}}' --command -- sleep 300
k -n "$ns" wait --for=jsonpath='{.status.conditions[?(@.type=="PodScheduled")].reason}'=Unschedulable pod/synthetic-pending --timeout=120s
docker run -d --name "$name" -p 127.0.0.1::11434 -e OLLAMA_NO_CLOUD=1 ollama/ollama:0.40.18 >/dev/null
endpoint="http://$(docker port "$name" 11434/tcp)"
[[ $endpoint == http://127.0.0.1:* ]] || exit 2
for _ in $(seq 1 60); do if curl -fsS "$endpoint/api/version" >/dev/null 2>&1; then break; fi; sleep 1; done
curl -fsS "$endpoint/api/version" >/dev/null
docker exec "$name" ollama pull qwen2.5:0.5b
k8sgpt --config "$root/config.yaml" auth add --backend ollama --model qwen2.5:0.5b --baseurl "$endpoint" --maxtokens 256
k8sgpt --config "$root/config.yaml" --kubeconfig "$cfg" analyze --namespace "$ns" --filter Pod --explain --backend ollama --anonymize --no-cache --output json > "$root/result.json"
python3 - "$root/result.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    result = json.load(stream)
items = result.get("results", [])
assert len(items) == 1, "expected one synthetic diagnostic"
assert items[0]["kind"] == "Pod"
assert items[0].get("details"), "expected nonempty local model explanation"
print("PASS: K8sGPT diagnosed one synthetic unschedulable pod and Ollama returned a local explanation; no remediation executed")
PY
