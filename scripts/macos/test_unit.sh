#!/bin/bash
set -e
cd "$(dirname "$0")/../.."
python3.12 -m pytest tests/ -v
