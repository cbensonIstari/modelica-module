"""Compare two Modelica models and identify differences."""

import logging
import os
from typing import Any, Dict, List

from modelica_module.services.component_extractor import extract_components
from modelica_module.services.connection_extractor import extract_connections
from modelica_module.services.parameter_extractor import extract_parameters

logger = logging.getLogger(__name__)


def compare_models(file_path_a: str, file_path_b: str) -> Dict[str, Any]:
    """Compare two Modelica models and identify added, removed, and modified elements.

    Args:
        file_path_a: Path to the first .mo file (baseline).
        file_path_b: Path to the second .mo file (comparison).

    Returns:
        Dictionary with comparison results.
    """
    if not os.path.exists(file_path_a):
        raise FileNotFoundError(f"Modelica file not found: {file_path_a}")
    if not os.path.exists(file_path_b):
        raise FileNotFoundError(f"Modelica file not found: {file_path_b}")

    # Extract from both models
    comps_a = extract_components(file_path_a)
    comps_b = extract_components(file_path_b)
    conns_a = extract_connections(file_path_a)
    conns_b = extract_connections(file_path_b)
    params_a = extract_parameters(file_path_a)
    params_b = extract_parameters(file_path_b)

    # Compare components
    comp_dict_a = {c["name"]: c for c in comps_a["components"]}
    comp_dict_b = {c["name"]: c for c in comps_b["components"]}

    added_components: List[Dict[str, Any]] = []
    removed_components: List[Dict[str, Any]] = []
    modified_components: List[Dict[str, Any]] = []

    for name, comp in comp_dict_b.items():
        if name not in comp_dict_a:
            added_components.append({"type": comp["type"], "name": name})
        else:
            # Check for modifications
            old_comp = comp_dict_a[name]
            changes: Dict[str, Any] = {}
            if comp["type"] != old_comp["type"]:
                changes["type"] = {"old": old_comp["type"], "new": comp["type"]}
            if comp["modifications"] != old_comp["modifications"]:
                for k, v in comp["modifications"].items():
                    old_v = old_comp["modifications"].get(k, "")
                    if v != old_v:
                        changes[k] = {"old": old_v, "new": v}
                for k in old_comp["modifications"]:
                    if k not in comp["modifications"]:
                        changes[k] = {"old": old_comp["modifications"][k], "new": ""}
            if changes:
                modified_components.append({"name": name, "changes": changes})

    for name in comp_dict_a:
        if name not in comp_dict_b:
            removed_components.append({"type": comp_dict_a[name]["type"], "name": name})

    # Compare connections
    conn_set_a = {(c["from_port"], c["to_port"]) for c in conns_a["connections"]}
    conn_set_b = {(c["from_port"], c["to_port"]) for c in conns_b["connections"]}

    added_connections = [
        {"from_port": fp, "to_port": tp}
        for fp, tp in conn_set_b - conn_set_a
    ]
    removed_connections = [
        {"from_port": fp, "to_port": tp}
        for fp, tp in conn_set_a - conn_set_b
    ]
    unchanged_connections = [
        {"from_port": fp, "to_port": tp}
        for fp, tp in conn_set_a & conn_set_b
    ]

    # Compare parameters
    param_dict_a = {p["name"]: p for p in params_a["parameters"]}
    param_dict_b = {p["name"]: p for p in params_b["parameters"]}

    added_parameters: List[Dict[str, Any]] = []
    removed_parameters: List[Dict[str, Any]] = []
    modified_parameters: List[Dict[str, Any]] = []

    for name, param in param_dict_b.items():
        if name not in param_dict_a:
            added_parameters.append({
                "name": name,
                "type": param["type"],
                "default_value": param["default_value"],
            })
        else:
            old_param = param_dict_a[name]
            if param["default_value"] != old_param["default_value"]:
                modified_parameters.append({
                    "name": name,
                    "old_default": old_param["default_value"],
                    "new_default": param["default_value"],
                })

    for name in param_dict_a:
        if name not in param_dict_b:
            removed_parameters.append({
                "name": name,
                "type": param_dict_a[name]["type"],
                "default_value": param_dict_a[name]["default_value"],
            })

    # Summary
    total_changes = (
        len(added_components) + len(removed_components) + len(modified_components)
        + len(added_connections) + len(removed_connections)
        + len(added_parameters) + len(removed_parameters) + len(modified_parameters)
    )

    # Breaking change heuristic: removed components/connections/params
    is_breaking = (
        len(removed_components) > 0
        or len(removed_connections) > 0
        or len(removed_parameters) > 0
    )

    result = {
        "model_a": os.path.basename(file_path_a),
        "model_b": os.path.basename(file_path_b),
        "model_a_name": comps_a["model_name"],
        "model_b_name": comps_b["model_name"],
        "components": {
            "added": added_components,
            "removed": removed_components,
            "modified": modified_components,
        },
        "connections": {
            "added": added_connections,
            "removed": removed_connections,
            "unchanged": unchanged_connections,
        },
        "parameters": {
            "added": added_parameters,
            "removed": removed_parameters,
            "modified": modified_parameters,
        },
        "summary": {
            "total_changes": total_changes,
            "components_changed": len(added_components) + len(removed_components) + len(modified_components),
            "connections_changed": len(added_connections) + len(removed_connections),
            "parameters_changed": len(added_parameters) + len(removed_parameters) + len(modified_parameters),
            "is_breaking_change": is_breaking,
        },
    }

    logger.info(
        f"Compared '{result['model_a_name']}' vs '{result['model_b_name']}': "
        f"{total_changes} total changes"
    )
    return result
