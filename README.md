# Kubernetes AI Cluster Triage with K8sGPT and Ollama

An original local-first cluster-triage lab. It deploys Ollama inside a dedicated namespace and
configures K8sGPT to send anonymised Kubernetes diagnostic prompts to the local model endpoint.
It is intended for Kind, Minikube, or a non-production test cluster—not a production incident
response system.

## Prerequisites

- Kubernetes cluster and `kubectl`
- Helm 3
- At least 8 GB RAM available for the local model

## Verified read-only baseline

The deterministic baseline consumes Kubernetes EventList JSON and produces a categorized report without executing any commands or remediation. Unknown reasons are generalized; messages and object identifiers are not copied into the report. This baseline is not an LLM.

```bash
python3 -W error -m unittest -v
python3 triage.py fixtures/events.json
```

For an isolated local Kind namespace only, a read-only event export can be supplied as input:

```bash
kubectl --kubeconfig ./triage-local.kubeconfig -n YOUR_LOCAL_NAMESPACE get events -o json > local-events.json
python3 triage.py local-events.json
```

Do not commit raw event exports. Review all recommendations; no automatic cluster mutations are implemented.

Verified 26 November 2026: three strict unit tests passed, the synthetic fixture categorized three warnings correctly, and a read-only EventList from the disposable Java lab categorized two startup health warnings without exposing raw event text. Kustomize rendering passed.

## Verified local K8sGPT/Ollama integration

With Docker, Kind, kubectl and the official K8sGPT CLI v0.4.39 installed:

```bash
kind create cluster --name triage-local --image kindest/node:v1.34.3 --kubeconfig ./triage-local.kubeconfig
bash scripts/verify-local-ai.sh ./triage-local.kubeconfig
kind delete cluster --name triage-local --kubeconfig ./triage-local.kubeconfig
```

The script uses only its newly created synthetic namespace and creates one deliberately unschedulable Pod by requesting a nonexistent node label. It starts an isolated Ollama 0.40.18 container bound to a dynamically allocated loopback port, downloads the local `qwen2.5:0.5b` model, uses a separate temporary K8sGPT configuration and invokes the Pod analyzer with anonymization, no cache and the local Ollama backend. The script checks that an explanation was returned; it never interprets it as a command or executes remediation. No actual cluster data is used, and event content must not be considered anonymized by the CLI.

Verified 29 November 2026: K8sGPT v0.4.39 diagnosed the single synthetic unschedulable pod and Ollama returned a nonempty explanation locally. The test does not establish factual accuracy, safety of arbitrary AI recommendations or production RBAC. The temporary namespace, container, model volume and config are cleaned up. See [K8sGPT provider documentation](https://docs.k8sgpt.ai/reference/providers/backend/).

## Read-only synthetic evaluation

```bash
python3 -W error -m unittest -v
python3 evaluate.py
bash scripts/verify-evaluation.sh
```

The six fixed, allowlisted synthetic warning reasons have labelled expected categories. The evaluator scores the deterministic baseline and optional local Ollama `qwen2.5:0.5b` model, rejects remote endpoints/arbitrary input, constrains model output to one predefined category, and records aggregate accuracy, invalid responses and a confusion matrix. No model output is executed or used to mutate a cluster.

Verified 30 November 2026: all six unit tests passed. In one actual local evaluation, the deterministic baseline classified 6/6 fixtures correctly (100%), while the small model classified 3/6 correctly (50%; zero invalid category responses). It confused capacity and storage with availability and health with unclassified. This tiny synthetic benchmark is not general model accuracy; the model should not be trusted for autonomous incident decisions. Human review remains required, and no remediation is implemented.

### Prompt comparison and mandatory human review

```bash
python3 -W error -m unittest -v
python3 prompt_review.py
bash scripts/verify-evaluation.sh
```

Twelve fixed synthetic reports cover build/test pipelines, capacity, observability, cost, model quality and insufficient evidence. The lab compares a zero-shot classification prompt with an explicit category rubric, using the same constrained JSON schema for both. Output must contain exactly one allowlisted category and `review_required: true`. Invalid output is discarded; every row, including correct classifications, is marked human-review-only, and no action or release decision is executed. The labelled control is an answer-key check of the evaluator, not a competing model.

Verified 30 November 2026: all ten offline tests passed; the public model download initially returned an HTTP 503 and the bounded retry succeeded. In one actual local Ollama 0.40.18 / qwen2.5:0.5b run, the labelled control matched 12/12; the zero-shot and structured variants each matched only 3/12 with nine mismatches and zero invalid responses. The structured rubric did not improve this small benchmark. This result is a reason to require human review, not a recommendation to rely on the model. No external model endpoint or raw operational data was used, and there were zero automated actions.

## Optional inherited Kubernetes deployment (not end-to-end verified)

```bash
kind create cluster --name triage-local --image kindest/node:v1.34.3 --kubeconfig ./triage-local.kubeconfig
kubectl --kubeconfig ./triage-local.kubeconfig apply -k k8s
kubectl --kubeconfig ./triage-local.kubeconfig -n ai-triage rollout status deployment/ollama
```

The inherited Helm values are an integration starting point, not a validated release. Review the official K8sGPT chart schema and least-privilege RBAC before installing it, and verify local model availability separately. This repository contains no cluster credentials, model tokens, or production manifests. Delete only the disposable cluster when done.
