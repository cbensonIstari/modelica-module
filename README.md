# modelica-module

Istari integration module for parsing and analyzing Modelica `.mo` files. Extracts model structure, components, connections, parameters, extends clauses, and experiment annotations using [modelica-builder](https://github.com/urbanopt/modelica-builder) (NREL) with its ANTLR4-generated AST.

**This module is informational** -- it parses `.mo` files and extracts structured data. It does not execute or simulate Modelica models. For simulation execution, use an FMU-based module (e.g., [fmpy-module](https://github.com/cbensonIstari/fmpy-module)).

**Domain:** 2.5 Dynamic Simulation  
**Pattern:** A: Pure Python (modelica-builder + ANTLR4)  
**Namespace:** `@istari:modelica-module`  
**Version:** 1.0.0

---

## Architecture

```
 .mo file ──► modelica-builder (ANTLR4 parser) ──► AST walk ──► structured JSON

 ┌──────────────────────────────────────────────────────────────────────┐
 │  modelica_module/                                                    │
 │  ├── functions/                                                      │
 │  │   ├── parse_modelica.py        @istari:ParseModelica              │
 │  │   ├── extract_components.py    @istari:ExtractComponents          │
 │  │   ├── extract_connections.py   @istari:ExtractConnections         │
 │  │   ├── extract_parameters.py    @istari:ExtractParameters          │
 │  │   ├── compare_models.py        @istari:CompareModels              │
 │  │   ├── registry.py              Function registration              │
 │  │   └── base/function_io.py      Istari I/O types                   │
 │  ├── services/                                                       │
 │  │   ├── model_parser.py          Full model structure + extends +   │
 │  │   │                            experiment annotations             │
 │  │   ├── component_extractor.py   Component declarations             │
 │  │   ├── connection_extractor.py  connect() equations + graph        │
 │  │   ├── parameter_extractor.py   Parameter decls with units         │
 │  │   └── model_comparator.py      Diff two models                    │
 │  ├── __main__.py                  CLI entrypoint                     │
 │  ├── module_config.py             Config loader                      │
 │  └── logging_config.py            Logging setup                      │
 └──────────────────────────────────────────────────────────────────────┘
```

### Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| modelica-builder | >= 0.3.0 | NREL Modelica parser (ANTLR4-based AST) |
| antlr4-python3-runtime | >= 4.9 | ANTLR4 runtime for AST traversal |
| pydantic | ^2.11 | Input/output schema validation |

---

## Functions

### 1. ParseModelica

**Full model structure extraction.** Parses a `.mo` file and returns the complete model: name, within clause, model type, extends clauses, experiment annotations, components, parameters, connections, equations, and statistics.

| Field | Value |
|-------|-------|
| Key | `@istari:ParseModelica` |
| Input | `input_model` (user_model) -- `.mo` file |
| Outputs | `model_structure.json`, `metadata.json` |

<details>
<summary>Sample input</summary>

```json
{
  "input_model": {
    "type": "user_model",
    "value": "/path/to/dc_motor.mo"
  }
}
```

**dc_motor.mo:**
```modelica
within Examples;
model DCMotor
  parameter Real R = 1.0 "Resistance [Ohm]";
  parameter Real L = 0.01 "Inductance [H]";
  parameter Real J = 0.01 "Inertia [kg.m2]";
  Modelica.Electrical.Analog.Basic.Resistor resistor(R=R);
  Modelica.Electrical.Analog.Basic.Inductor inductor(L=L);
  Modelica.Mechanics.Rotational.Components.Inertia inertia(J=J);
equation
  connect(resistor.n, inductor.p);
  connect(inductor.n, emf.p);
end DCMotor;
```
</details>

<details>
<summary>Sample output (model_structure.json)</summary>

```json
{
  "source_file": "dc_motor.mo",
  "model_name": "DCMotor",
  "within_clause": "Examples",
  "model_type": "model",
  "extends": [],
  "components": [
    {
      "type": "Modelica.Electrical.Analog.Basic.Resistor",
      "name": "resistor",
      "modifications": {"R": "R"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    },
    {
      "type": "Modelica.Electrical.Analog.Basic.Inductor",
      "name": "inductor",
      "modifications": {"L": "L"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    },
    {
      "type": "Modelica.Mechanics.Rotational.Components.Inertia",
      "name": "inertia",
      "modifications": {"J": "J"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    }
  ],
  "parameters": [
    {"name": "R", "type": "Real", "default_value": "1.0", "unit": "Ohm", "description": "Resistance [Ohm]"},
    {"name": "L", "type": "Real", "default_value": "0.01", "unit": "H", "description": "Inductance [H]"},
    {"name": "J", "type": "Real", "default_value": "0.01", "unit": "kg.m2", "description": "Inertia [kg.m2]"}
  ],
  "connections": [
    {"from_port": "resistor.n", "to_port": "inductor.p", "from_component": "resistor", "to_component": "inductor"},
    {"from_port": "inductor.n", "to_port": "emf.p", "from_component": "inductor", "to_component": "emf"}
  ],
  "equations": ["connect(resistor.n,inductor.p)", "connect(inductor.n,emf.p)"],
  "statistics": {
    "num_components": 3,
    "num_parameters": 3,
    "num_connections": 2,
    "num_equations": 2
  }
}
```
</details>

### 2. ExtractComponents

**Component declaration extraction.** Returns all component instances with types, modifications, descriptions, and package-level statistics.

| Field | Value |
|-------|-------|
| Key | `@istari:ExtractComponents` |
| Input | `input_model` (user_model) -- `.mo` file |
| Outputs | `components.json`, `metadata.json` |

<details>
<summary>Sample output (components.json)</summary>

```json
{
  "source_file": "dc_motor.mo",
  "model_name": "DCMotor",
  "components": [
    {
      "type": "Modelica.Electrical.Analog.Basic.Resistor",
      "name": "resistor",
      "modifications": {"R": "R"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    },
    {
      "type": "Modelica.Electrical.Analog.Basic.Inductor",
      "name": "inductor",
      "modifications": {"L": "L"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    },
    {
      "type": "Modelica.Mechanics.Rotational.Components.Inertia",
      "name": "inertia",
      "modifications": {"J": "J"},
      "description": "",
      "is_replaceable": false,
      "visibility": "public"
    }
  ],
  "statistics": {
    "total_components": 3,
    "unique_types": 3,
    "by_package": {
      "Modelica.Electrical.Analog.Basic": 2,
      "Modelica.Mechanics.Rotational.Components": 1
    }
  }
}
```
</details>

### 3. ExtractConnections

**Connection graph extraction.** Returns all `connect()` equations with port-level detail, builds a connection graph with nodes/edges, and checks full connectivity via BFS.

| Field | Value |
|-------|-------|
| Key | `@istari:ExtractConnections` |
| Input | `input_model` (user_model) -- `.mo` file |
| Outputs | `connections.json`, `metadata.json` |

<details>
<summary>Sample output (connections.json)</summary>

```json
{
  "source_file": "dc_motor.mo",
  "model_name": "DCMotor",
  "connections": [
    {"from_port": "resistor.n", "to_port": "inductor.p", "from_component": "resistor", "to_component": "inductor"},
    {"from_port": "inductor.n", "to_port": "emf.p", "from_component": "inductor", "to_component": "emf"}
  ],
  "connection_graph": {
    "nodes": ["emf", "inductor", "resistor"],
    "edges": [
      {"source": "resistor", "target": "inductor", "port_pair": ["n", "p"]},
      {"source": "inductor", "target": "emf", "port_pair": ["n", "p"]}
    ]
  },
  "statistics": {
    "total_connections": 2,
    "unique_components_connected": 3,
    "is_fully_connected": true
  }
}
```
</details>

### 4. ExtractParameters

**Parameter declaration extraction.** Returns all `parameter` declarations with types, default values, units (parsed from description brackets), and type-level statistics.

| Field | Value |
|-------|-------|
| Key | `@istari:ExtractParameters` |
| Input | `input_model` (user_model) -- `.mo` file |
| Outputs | `parameters.json`, `metadata.json` |

<details>
<summary>Sample output (parameters.json)</summary>

```json
{
  "source_file": "dc_motor.mo",
  "model_name": "DCMotor",
  "parameters": [
    {"name": "R", "type": "Real", "default_value": "1.0", "unit": "Ohm", "description": "Resistance [Ohm]"},
    {"name": "L", "type": "Real", "default_value": "0.01", "unit": "H", "description": "Inductance [H]"},
    {"name": "J", "type": "Real", "default_value": "0.01", "unit": "kg.m2", "description": "Inertia [kg.m2]"}
  ],
  "statistics": {
    "total_parameters": 3,
    "by_type": {"Real": 3},
    "all_have_defaults": true
  }
}
```
</details>

### 5. CompareModels

**Model diff.** Compares two `.mo` files and identifies added, removed, and modified components, connections, and parameters. Flags breaking changes (removals).

| Field | Value |
|-------|-------|
| Key | `@istari:CompareModels` |
| Inputs | `input_model` (user_model) -- baseline `.mo`, `second_model` (user_model) -- comparison `.mo` |
| Outputs | `comparison.json`, `metadata.json` |

<details>
<summary>Sample output (comparison.json)</summary>

```json
{
  "model_a": "dc_motor.mo",
  "model_b": "dc_motor_v2.mo",
  "model_a_name": "DCMotor",
  "model_b_name": "DCMotor",
  "components": {
    "added": [{"type": "Modelica.Electrical.Analog.Basic.Capacitor", "name": "capacitor"}],
    "removed": [],
    "modified": [{"name": "resistor", "changes": {"R": {"old": "R", "new": "2*R"}}}]
  },
  "connections": {
    "added": [{"from_port": "capacitor.p", "to_port": "resistor.p"}],
    "removed": [],
    "unchanged": [
      {"from_port": "resistor.n", "to_port": "inductor.p"},
      {"from_port": "inductor.n", "to_port": "emf.p"}
    ]
  },
  "parameters": {
    "added": [{"name": "C", "type": "Real", "default_value": "0.001"}],
    "removed": [],
    "modified": [{"name": "R", "old_default": "1.0", "new_default": "2.0"}]
  },
  "summary": {
    "total_changes": 4,
    "components_changed": 2,
    "connections_changed": 1,
    "parameters_changed": 2,
    "is_breaking_change": false
  }
}
```
</details>

---

## Extends Clauses and Experiment Annotations

The parser extracts **extends clauses** (model inheritance) and **experiment annotations** (simulation setup) from the AST. These were added to address design challenge HIGH findings #1 and #2.

**Extends clause example:**
```modelica
model DCMotorExtended
  extends DCMotor;
end DCMotorExtended;
```

Produces:
```json
{
  "extends": [{"base_class": "DCMotor", "modifications": {}}]
}
```

**Experiment annotation example:**
```modelica
annotation(experiment(StartTime=0, StopTime=10, Tolerance=1e-6, Interval=0.01));
```

Produces:
```json
{
  "experiment_annotation": {
    "StartTime": "0",
    "StopTime": "10",
    "Tolerance": "1e-6",
    "Interval": "0.01"
  }
}
```

These fields appear in the `ParseModelica` output when present in the model. The `extended_model.mo` test fixture exercises both features.

---

## FMU Bridge (Future Work)

This module parses Modelica **source files** (`.mo`). It does **not** compile or simulate models. To simulate a Modelica model:

1. Use a Modelica compiler (OpenModelica, Dymola, JModelica) to export an FMU
2. Use [fmpy-module](https://github.com/cbensonIstari/fmpy-module) to simulate the FMU on the Istari platform

A future bridge could chain: `.mo` parse (this module) --> FMU compilation --> FMU simulation (fmpy-module). The experiment annotation extraction provides the simulation parameters needed for this chain.

---

## Platform Verification

Tested on the live Istari platform with the Istari agent. All 5 functions reached COMPLETED status.

**Platform:** https://fileservice-v2.demo.istari.app

| Function | Status | Job ID | Duration |
|----------|--------|--------|----------|
| @istari:ParseModelica | COMPLETED | `bf04d3a1-8817-49c3-994b-183cc96ae22b` | 166s |
| @istari:ExtractComponents | COMPLETED | `46d6f0c2-e09b-48c5-8ee9-576468740758` | 91s |
| @istari:ExtractConnections | COMPLETED | `543b3fe6-699c-4022-82a7-f99cdb9d5a12` | 75s |
| @istari:ExtractParameters | COMPLETED | `ac3f2f86-30d5-49f0-b7e4-2512d0281457` | 45s |
| @istari:CompareModels | COMPLETED | `92a626fe-d5bc-40ca-8535-ada9e162d2d5` | 76s |

**Models uploaded:**
- `dc_motor` -- `aca26c42-4c85-4bc8-86c1-88ca8cfbd7bf`
- `dc_motor_v2` -- `ab3848f0-ef5b-4337-902c-99ba98da8f11`

**Status timeline:** All jobs submitted 2026-04-01, polled at 15s intervals with 300s timeout. Smoke test (ParseModelica) ran first to validate agent connectivity. CompareModels used NewSource pattern with `relationship_identifiers` for two-model input.

**Verdict: 5/5 PASS**

---

## Test Results

### Unit Tests: 18/18 pass

```
tests/test_core.py — 18 tests covering all 5 functions + error handling
  - ParseModelica: dc_motor (full structure), extended_model (extends + experiment)
  - ExtractComponents: dc_motor (3 components, 2 packages), empty_model (0)
  - ExtractConnections: dc_motor (2 connections, graph connectivity), spring_mass_damper (4 connections, fully connected)
  - ExtractParameters: dc_motor (3 params, units from descriptions), empty_model (0)
  - CompareModels: dc_motor vs dc_motor_v2 (4 changes: added capacitor, modified R, added C param, added connection)
  - Error handling: FileNotFoundError, ValueError on invalid syntax
```

### Binary Tests: pass

Built with PyInstaller (`--onefile --collect-all modelica_builder --collect-all antlr4`). Binary tested ParseModelica and CompareModels via CLI.

### Test Fixtures

| Fixture | Components | Params | Connections | Purpose |
|---------|-----------|--------|-------------|---------|
| dc_motor.mo | 3 | 3 | 2 | Primary happy path |
| dc_motor_v2.mo | 4 | 4 | 3 | Comparison target (adds capacitor, changes R) |
| spring_mass_damper.mo | 4 | -- | 4 | Fully connected graph |
| empty_model.mo | 0 | 0 | 0 | Zero-element edge case |
| extended_model.mo | 0 | 1 | 0 | Extends clause + experiment annotation |

---

## Use Cases

- **Model inventory**: Parse all `.mo` files in a Modelica library to catalog components and parameters
- **Design review**: Extract parameters to verify that all physical constants have units and defaults
- **Change tracking**: Compare model versions to identify what changed between releases
- **Dependency analysis**: Use connection graphs to understand component coupling
- **Simulation setup audit**: Extract experiment annotations to verify simulation parameters before compilation
- **Model inheritance tracking**: Extract extends clauses to understand model hierarchy

---

## Setup

### Prerequisites

- Python >= 3.12, < 3.13
- Poetry (for dependency management)

### Install

```bash
git clone https://github.com/cbensonIstari/modelica-module.git
cd modelica-module
poetry install
```

### Run locally

```bash
# Create input JSON
echo '{"input_model": {"type": "user_model", "value": "tests/test_inputs/dc_motor.mo"}}' > /tmp/input.json

# Run ParseModelica
PYTHONPATH=. python -m modelica_module ParseModelica \
  --input-file /tmp/input.json \
  --output-file /tmp/output.json \
  --temp-dir /tmp/modelica_out
```

### Build binary

```bash
poetry run pyinstaller --onefile \
  --collect-all modelica_builder \
  --collect-all antlr4 \
  --name=modelica_module \
  modelica_module/__main__.py
```

### Run tests

```bash
PYTHONPATH=. poetry run pytest tests/test_core.py -v
```

---

## Istari System

**Live system URL:** https://fileservice-v2.demo.istari.app

The module is deployed to the Istari agent and processes jobs submitted through the platform. Models are uploaded via `add_model`, jobs are submitted with function keys (`@istari:ParseModelica`, etc.), and the agent picks up and executes them.

For CompareModels, use the NewSource pattern with `relationship_identifiers`:
```python
sources = [
    NewSource(revision_id=model_a.revision.id, relationship_identifier="input_model"),
    NewSource(revision_id=model_b.revision.id, relationship_identifier="second_model"),
]
```

---

## Challenge Results

| Phase | Verdict | Critical | High | Medium | Low |
|-------|---------|----------|------|--------|-----|
| Design | PASS_WITH_CONDITIONS | 0 | 3 | 2 | 2 |
| Build | PASS_WITH_CONDITIONS | 0 | 0 | 1 | 0 |
| Test | PASS_WITH_CONDITIONS | 0 | 0 | 2 | 5 |
| Docs | See below | -- | -- | -- | -- |

All design HIGH findings were resolved: extends extraction (HIGH #1), experiment annotation extraction (HIGH #2), and FMU bridge documentation (HIGH #3, addressed in this README).
