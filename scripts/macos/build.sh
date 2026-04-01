#!/bin/bash
set -e
cd "$(dirname "$0")/../.."
pyinstaller --onefile --collect-all modelica_builder --collect-all antlr4 --name modelica_module modelica_module/__main__.py
cp dist/modelica_module .
