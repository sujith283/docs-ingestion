#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1
python -m crawler.cli -c docs_sources.yaml
