#!/bin/bash
set -e
python3.12 -m pip install -e ".[dev]" 2>/dev/null || python3.12 -m pip install -e .
python3.12 -m pip install pytest pyinstaller ruff
