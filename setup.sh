#!/bin/sh
set -eu
cd "$(dirname "$0")"
docker build -t pod-lens-mcp:1 .
docker mcp profile create --name "Pod Lens" --id pod-lens --server docker://pod-lens-mcp:1
