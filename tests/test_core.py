"""Core tests for modelica-module — covers all 5 functions and edge cases."""

import json
import os

import pytest

from modelica_module.services.component_extractor import extract_components
from modelica_module.services.connection_extractor import extract_connections
from modelica_module.services.model_comparator import compare_models
from modelica_module.services.model_parser import parse_modelica_file
from modelica_module.services.parameter_extractor import extract_parameters


# === L1: Parse DC motor ===
class TestParseModelica:
    def test_parse_dc_motor(self, dc_motor_path):
        result = parse_modelica_file(dc_motor_path)
        assert result["model_name"] == "DCMotor"
        assert result["within_clause"] == "Examples"
        assert result["model_type"] == "model"
        assert result["statistics"]["num_components"] == 3
        assert result["statistics"]["num_parameters"] == 3
        assert result["statistics"]["num_connections"] == 2

    # === L2: Parse spring-mass-damper ===
    def test_parse_spring_mass_damper(self, spring_mass_damper_path):
        result = parse_modelica_file(spring_mass_damper_path)
        assert result["model_name"] == "SpringMassDamper"
        assert result["within_clause"] == "Examples"
        assert result["statistics"]["num_components"] == 4
        assert result["statistics"]["num_parameters"] == 3
        assert result["statistics"]["num_connections"] == 4

    # === L3: Parse empty model ===
    def test_parse_empty_model(self, empty_model_path):
        result = parse_modelica_file(empty_model_path)
        assert result["model_name"] == "EmptyModel"
        assert result["within_clause"] is None
        assert result["statistics"]["num_components"] == 0
        assert result["statistics"]["num_parameters"] == 0
        assert result["statistics"]["num_connections"] == 0

    # === L12: Error: nonexistent file ===
    def test_parse_nonexistent_file(self):
        with pytest.raises(FileNotFoundError):
            parse_modelica_file("/nonexistent/path.mo")

    # === L13: Error: invalid .mo syntax ===
    def test_parse_invalid_syntax(self, temp_dir):
        bad_file = os.path.join(temp_dir, "bad.mo")
        with open(bad_file, "w") as f:
            f.write("this is not valid modelica syntax {{{")
        with pytest.raises(ValueError):
            parse_modelica_file(bad_file)

    # === Extends extraction (design challenge HIGH #1) ===
    def test_parse_extends(self, extended_model_path):
        result = parse_modelica_file(extended_model_path)
        assert result["model_name"] == "DCMotorExtended"
        assert len(result["extends"]) == 1
        assert result["extends"][0]["base_class"] == "DCMotor"
        assert result["statistics"]["num_extends"] == 1

    # === Experiment annotation (design challenge HIGH #2) ===
    def test_parse_experiment_annotation(self, extended_model_path):
        result = parse_modelica_file(extended_model_path)
        assert "experiment_annotation" in result
        exp = result["experiment_annotation"]
        assert exp["StartTime"] == "0"
        assert exp["StopTime"] == "10"
        assert exp["Tolerance"] == "1e-6"
        assert exp["Interval"] == "0.01"


# === L4-L5: Extract components ===
class TestExtractComponents:
    def test_extract_dc_motor_components(self, dc_motor_path):
        result = extract_components(dc_motor_path)
        assert result["model_name"] == "DCMotor"
        assert len(result["components"]) == 3
        comp_names = [c["name"] for c in result["components"]]
        assert "resistor" in comp_names
        assert "inductor" in comp_names
        assert "inertia" in comp_names

        # Check types
        resistor = next(c for c in result["components"] if c["name"] == "resistor")
        assert resistor["type"] == "Modelica.Electrical.Analog.Basic.Resistor"
        assert resistor["modifications"]["R"] == "R"

    def test_extract_components_package_stats(self, dc_motor_path):
        result = extract_components(dc_motor_path)
        stats = result["statistics"]
        assert stats["total_components"] == 3
        assert stats["unique_types"] == 3
        assert "Modelica.Electrical.Analog.Basic" in stats["by_package"]
        assert "Modelica.Mechanics.Rotational.Components" in stats["by_package"]

    # === L15: Empty model edge case ===
    def test_extract_empty_model_components(self, empty_model_path):
        result = extract_components(empty_model_path)
        assert result["components"] == []
        assert result["statistics"]["total_components"] == 0


# === L6-L7: Extract connections ===
class TestExtractConnections:
    def test_extract_dc_motor_connections(self, dc_motor_path):
        result = extract_connections(dc_motor_path)
        assert result["model_name"] == "DCMotor"
        assert len(result["connections"]) == 2
        conn_pairs = [(c["from_port"], c["to_port"]) for c in result["connections"]]
        assert ("resistor.n", "inductor.p") in conn_pairs
        assert ("inductor.n", "emf.p") in conn_pairs

    def test_extract_spring_mass_connections_graph(self, spring_mass_damper_path):
        result = extract_connections(spring_mass_damper_path)
        assert len(result["connections"]) == 4
        graph = result["connection_graph"]
        assert len(graph["edges"]) == 4
        assert set(graph["nodes"]) == {"spring", "fixed", "mass", "damper"}
        assert result["statistics"]["is_fully_connected"] is True


# === L8-L9: Extract parameters ===
class TestExtractParameters:
    def test_extract_dc_motor_parameters(self, dc_motor_path):
        result = extract_parameters(dc_motor_path)
        assert result["model_name"] == "DCMotor"
        assert len(result["parameters"]) == 3

        param_r = next(p for p in result["parameters"] if p["name"] == "R")
        assert param_r["default_value"] == "1.0"
        assert param_r["unit"] == "Ohm"

        param_l = next(p for p in result["parameters"] if p["name"] == "L")
        assert param_l["default_value"] == "0.01"
        assert param_l["unit"] == "H"

        param_j = next(p for p in result["parameters"] if p["name"] == "J")
        assert param_j["default_value"] == "0.01"
        assert param_j["unit"] == "kg.m2"

    def test_extract_parameters_types(self, dc_motor_path):
        result = extract_parameters(dc_motor_path)
        for p in result["parameters"]:
            assert p["type"] == "Real"
        assert result["statistics"]["by_type"]["Real"] == 3
        assert result["statistics"]["all_have_defaults"] is True


# === L10-L11: Compare models ===
class TestCompareModels:
    def test_compare_dc_motor_versions(self, dc_motor_path, dc_motor_v2_path):
        result = compare_models(dc_motor_path, dc_motor_v2_path)
        assert result["model_a_name"] == "DCMotor"
        assert result["model_b_name"] == "DCMotor"

        # Added components
        added_names = [c["name"] for c in result["components"]["added"]]
        assert "capacitor" in added_names

        # Modified parameters
        mod_params = [p["name"] for p in result["parameters"]["modified"]]
        assert "R" in mod_params
        r_mod = next(p for p in result["parameters"]["modified"] if p["name"] == "R")
        assert r_mod["old_default"] == "1.0"
        assert r_mod["new_default"] == "2.0"

        # Added parameters
        added_params = [p["name"] for p in result["parameters"]["added"]]
        assert "C" in added_params

        assert result["summary"]["total_changes"] > 0

    def test_compare_identical_models(self, dc_motor_path):
        result = compare_models(dc_motor_path, dc_motor_path)
        assert result["components"]["added"] == []
        assert result["components"]["removed"] == []
        assert result["components"]["modified"] == []
        assert result["parameters"]["added"] == []
        assert result["parameters"]["removed"] == []
        assert result["parameters"]["modified"] == []
        assert result["summary"]["total_changes"] == 0


# === L14: Istari wrapper format ===
class TestIstariWrapperFormat:
    def test_parse_with_istari_input_format(self, dc_motor_path, temp_dir):
        from modelica_module.functions.parse_modelica import parse_modelica_fn

        input_json = json.dumps({
            "input_model": {
                "type": "user_model",
                "value": dc_motor_path,
            }
        })

        outputs = parse_modelica_fn(input_json, temp_dir)
        assert len(outputs) == 2
        assert outputs[0].name == "model_structure_json"
        assert outputs[1].name == "metadata"

        # Verify output files exist and have correct content
        structure = json.loads(open(outputs[0].path).read())
        assert structure["model_name"] == "DCMotor"

    def test_compare_with_istari_input_format(self, dc_motor_path, dc_motor_v2_path, temp_dir):
        from modelica_module.functions.compare_models import compare_models_fn

        input_json = json.dumps({
            "input_model": {
                "type": "user_model",
                "value": dc_motor_path,
            },
            "second_model": {
                "type": "user_model",
                "value": dc_motor_v2_path,
            },
        })

        outputs = compare_models_fn(input_json, temp_dir)
        assert len(outputs) == 2
        comparison = json.loads(open(outputs[0].path).read())
        assert comparison["summary"]["total_changes"] > 0


# === PlotComponentTree ===
class TestPlotComponentTree:
    def test_plot_dc_motor(self, dc_motor_path, temp_dir):
        """PlotComponentTree produces a PNG for DC motor model."""
        from modelica_module.functions.plot_component_tree import plot_component_tree

        input_json = json.dumps({
            "input_model": {"type": "user_model", "value": dc_motor_path},
        })

        outputs = plot_component_tree(input_json, temp_dir)
        assert len(outputs) == 2

        plot_output = next(o for o in outputs if o.name == "component_tree_png")
        assert os.path.exists(plot_output.path)
        assert plot_output.path.endswith(".png")
        # PNG magic bytes
        with open(plot_output.path, "rb") as f:
            assert f.read(4) == b"\x89PNG"

        metadata_output = next(o for o in outputs if o.name == "metadata")
        metadata = json.loads(open(metadata_output.path).read())
        assert metadata["function"] == "PlotComponentTree"
        assert metadata["model_name"] == "DCMotor"
        assert metadata["statistics"]["num_components"] == 3
        assert metadata["statistics"]["num_parameters"] == 3
        assert metadata["output_dpi"] == 200

    def test_plot_spring_mass_damper(self, spring_mass_damper_path, temp_dir):
        """PlotComponentTree works with spring-mass-damper model."""
        from modelica_module.functions.plot_component_tree import plot_component_tree

        input_json = json.dumps({
            "input_model": {"type": "user_model", "value": spring_mass_damper_path},
        })

        outputs = plot_component_tree(input_json, temp_dir)
        assert len(outputs) == 2
        metadata = json.loads(open(outputs[1].path).read())
        assert metadata["model_name"] == "SpringMassDamper"
        assert metadata["statistics"]["num_components"] == 4

    def test_plot_empty_model(self, empty_model_path, temp_dir):
        """PlotComponentTree handles empty model gracefully."""
        from modelica_module.functions.plot_component_tree import plot_component_tree

        input_json = json.dumps({
            "input_model": {"type": "user_model", "value": empty_model_path},
        })

        outputs = plot_component_tree(input_json, temp_dir)
        assert len(outputs) == 2
        metadata = json.loads(open(outputs[1].path).read())
        assert metadata["statistics"]["num_components"] == 0

    def test_plot_nonexistent_file(self, temp_dir):
        """PlotComponentTree raises for nonexistent file."""
        from modelica_module.functions.plot_component_tree import plot_component_tree

        input_json = json.dumps({
            "input_model": {"type": "user_model", "value": "/nonexistent/path.mo"},
        })

        with pytest.raises((ValueError, FileNotFoundError)):
            plot_component_tree(input_json, temp_dir)

    def test_plot_registered(self):
        """PlotComponentTree is registered in FUNCTIONS."""
        from modelica_module.functions.registry import FUNCTIONS
        assert "PlotComponentTree" in FUNCTIONS
