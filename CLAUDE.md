# modelica-module

Istari integration module for Modelica `.mo` file parsing and analysis.

## Quick Reference

- **Namespace:** `@istari:modelica-module`
- **Functions:** ParseModelica, ExtractComponents, ExtractConnections, ExtractParameters, CompareModels
- **Domain:** 2.5 Dynamic Simulation
- **Pattern:** A: Pure Python (modelica-builder + ANTLR4)
- **Python:** >= 3.12, < 3.13

## Project Structure

```
modelica_module/
  functions/         -- Istari function wrappers (one per function)
  services/          -- Core logic (parser, extractors, comparator)
  base/              -- Istari I/O types (Input, Output, OutputType)
  __main__.py        -- CLI entrypoint
tests/
  test_core.py       -- 18 unit tests
  test_inputs/       -- 5 .mo fixtures
  results/           -- Platform test reports
```

## Key Commands

```bash
# Run tests
PYTHONPATH=. poetry run pytest tests/test_core.py -v

# Build binary
poetry run pyinstaller --onefile --collect-all modelica_builder --collect-all antlr4 --name=modelica_module modelica_module/__main__.py

# Lint
poetry run ruff check modelica_module/ tests/

# Run a function locally
echo '{"input_model": {"type": "user_model", "value": "tests/test_inputs/dc_motor.mo"}}' > /tmp/input.json
PYTHONPATH=. python -m modelica_module ParseModelica --input-file /tmp/input.json --output-file /tmp/output.json --temp-dir /tmp/out
```

## Architecture Notes

- All AST walking is manual (walks ANTLR4 context nodes directly) because modelica-builder's public API only exposes `get_name()` and basic editing. The `_tree` attribute gives access to the full AST.
- Extends clauses and experiment annotations are extracted in `model_parser.py` (design challenge HIGH #1 and #2).
- CompareModels uses two `user_model` inputs with `relationship_identifiers` pattern for platform jobs.
- Connection graphs use BFS to determine full connectivity.
- Parameters extract units from description string brackets (e.g., "Resistance [Ohm]" -> unit: "Ohm").

## Testing

- 18 unit tests in `test_core.py` covering all 5 functions + error cases
- 5 test fixtures: dc_motor, dc_motor_v2, spring_mass_damper, empty_model, extended_model
- Binary tested with ParseModelica and CompareModels
- 5/5 platform E2E jobs COMPLETED on live Istari agent
