#!/usr/bin/env bash
# Kept for old instructions. The real installer is cross-platform:  python3 scripts/setup.py
cd "$(dirname "$0")/.." && exec "${PYTHON:-python3}" scripts/setup.py "$@"
