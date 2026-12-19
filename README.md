# Pod Lens

Ask a local model why a Pod is stuck. The client reads one Pod with kubectl, converts it to six fields, calls a deterministic tool through Docker MCP Gateway, then asks Docker Model Runner to explain. No model-generated commands are run. See the [recorded test results and model mistakes](evidence.md).

## Fresh setup on macOS or Linux

Use a running Docker Desktop with Docker MCP Toolkit and Docker Model Runner, Python 3.9+, kind and kubectl. Tested on Apple Silicon with Docker Engine 29.10.1, MCP CLI v0.44.3, kind v0.33.0, Kubernetes v1.37.0 and Python 3.9.6. No pip packages. Downloads require network access and several GB of disk space. Run from this folder. Use a fresh folder and make sure no existing kind cluster or MCP profile uses the name pod-lens.

Run once per machine. If you already ran setup on this machine, keep the existing profile. To update just the server image use docker build -t pod-lens-mcp:1 .

```sh
docker desktop enable model-runner
docker model pull ai/llama3.2:3B-Q4_K_M
sh setup.sh
```

Create the lab. This step uses a separate administrator config for setup only. Do not point the demo manifest at a shared cluster.

```sh
mkdir -p .local
kind create cluster --name pod-lens --kubeconfig "$PWD/.local/config" --wait 120s
kubectl --kubeconfig .local/config --context kind-pod-lens apply -f demo.yaml
python3 reader.py
kubectl --kubeconfig .local/config --context kind-pod-lens -n pod-lens get pods
```

The reader token lasts about one hour. Repeat python3 reader.py if it expires. Keep .local private and out of source control.

## Ask

Give the Pods time to start. Rerun a question if an early snapshot is inconclusive.

```sh
python3 ask.py crash "Why is this container restarting?"
python3 ask.py pull "What failed? Give me one thing to check."
python3 ask.py pending "Why is this Pod still Pending?"
python3 ask.py pending --facts-only
python3 -B -m unittest -v
```

The last question skips inference but still requires the MCP gateway. If the gateway fails, check docker mcp profile show pod-lens and docker mcp gateway run --profile pod-lens --dry-run. Check docker model status if inference fails. On multi-container Pods specify --container NAME. Init containers, events, logs, network diagnostics and automatic remediation are out of scope.

For a different cluster, supply --kubeconfig PATH --context NAME --namespace NAME with a trusted, narrowly scoped reader config. The host receives the full Pod JSON in memory. Only derived flags, categories, restart count and exit code reach the tool. The model receives those facts, the assessment and your question. Keep secrets out of the question, which also appears in local process arguments. Treat model text as untrusted. A local model does not guarantee all Docker operations are offline.

## Clean up

Delete only the lab you created. The MCP profile and downloaded model can be reused.

```sh
kind delete cluster --name pod-lens --kubeconfig "$PWD/.local/config"
docker model unload ai/llama3.2:3B-Q4_K_M
```

Optional, if retiring this project and nothing else needs the assets, remove the profile with docker mcp profile remove pod-lens and the tool image with docker image rm pod-lens-mcp:1. Remove the stale private config and reader files from .local before rebuilding the cluster.
