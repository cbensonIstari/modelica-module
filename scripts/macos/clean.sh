#!/bin/bash
set -e
cd "$(dirname "$0")/../.."
rm -rf build/ dist/ *.spec __pycache__ .pytest_cache
rm -f modelica_module.log
