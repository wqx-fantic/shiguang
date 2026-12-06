#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUTPUT="${1:-/tmp/shiguang-deploy.tar.gz}"

echo "Packaging project from ${ROOT} -> ${OUTPUT}"

tar -czf "${OUTPUT}" \
  --exclude='node_modules' \
  --exclude='.venv' \
  --exclude='__pycache__' \
  --exclude='.pytest_cache' \
  --exclude='.ruff_cache' \
  --exclude='.git' \
  --exclude='deploy/.env' \
  --exclude='*.pyc' \
  -C "${ROOT}" \
  backend frontend collector deploy docs

echo "Done: ${OUTPUT} ($(du -h "${OUTPUT}" | cut -f1))"
