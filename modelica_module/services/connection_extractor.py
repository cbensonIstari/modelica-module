"""Extract connect() equations from Modelica .mo files by walking the AST."""

import logging
import os
from typing import Any, Dict, List

from modelica_builder.model import Model

logger = logging.getLogger(__name__)


def _get_composition(model: Model) -> Any:
    """Navigate AST to the Composition node."""
    tree = model._tree
    class_def = None
    for child in tree.children:
        if type(child).__name__ == "Class_definitionContext":
            class_def = child
            break
    if class_def is None:
        return None

    class_spec = class_def.children[1]
    long_spec = class_spec.children[0]
    for child in long_spec.children:
        if type(child).__name__ == "CompositionContext":
            return child
    return None


def extract_connections(file_path: str) -> Dict[str, Any]:
    """Extract all connect() equations and build a connection graph.

    Args:
        file_path: Path to the .mo file.

    Returns:
        Dictionary with connections list, graph, and statistics.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Modelica file not found: {file_path}")

    try:
        model = Model(file_path)
    except Exception as e:
        raise ValueError(f"Failed to parse Modelica file '{file_path}': {e}") from e

    name = model.get_name()
    composition = _get_composition(model)

    connections: List[Dict[str, str]] = []

    if composition is not None:
        for child in composition.children:
            if type(child).__name__ != "Equation_sectionContext":
                continue
            if child.children is None:
                continue
            for eq in child.children:
                if type(eq).__name__ != "EquationContext":
                    continue
                for sub in eq.children:
                    if type(sub).__name__ != "Connect_clauseContext":
                        continue

                    # Extract the two component references
                    refs = []
                    for cc_child in sub.children:
                        if type(cc_child).__name__ == "Component_referenceContext":
                            refs.append(cc_child.getText())

                    if len(refs) == 2:
                        from_port = refs[0]
                        to_port = refs[1]
                        # Extract component name (before first dot)
                        from_comp = from_port.split(".")[0] if "." in from_port else from_port
                        to_comp = to_port.split(".")[0] if "." in to_port else to_port

                        connections.append({
                            "from_port": from_port,
                            "to_port": to_port,
                            "from_component": from_comp,
                            "to_component": to_comp,
                        })

    # Build connection graph
    nodes_set: set = set()
    edges: List[Dict[str, Any]] = []
    for conn in connections:
        nodes_set.add(conn["from_component"])
        nodes_set.add(conn["to_component"])
        from_port_name = conn["from_port"].split(".")[-1] if "." in conn["from_port"] else ""
        to_port_name = conn["to_port"].split(".")[-1] if "." in conn["to_port"] else ""
        edges.append({
            "source": conn["from_component"],
            "target": conn["to_component"],
            "port_pair": [from_port_name, to_port_name],
        })

    nodes = sorted(nodes_set)

    # Check if fully connected (simple: all nodes reachable via BFS from first)
    is_fully_connected = False
    if nodes:
        adjacency: Dict[str, set] = {n: set() for n in nodes}
        for conn in connections:
            adjacency[conn["from_component"]].add(conn["to_component"])
            adjacency[conn["to_component"]].add(conn["from_component"])
        visited: set = set()
        queue = [nodes[0]]
        while queue:
            current = queue.pop(0)
            if current in visited:
                continue
            visited.add(current)
            for neighbor in adjacency.get(current, set()):
                if neighbor not in visited:
                    queue.append(neighbor)
        is_fully_connected = len(visited) == len(nodes)

    result = {
        "source_file": os.path.basename(file_path),
        "model_name": name,
        "connections": connections,
        "connection_graph": {
            "nodes": nodes,
            "edges": edges,
        },
        "statistics": {
            "total_connections": len(connections),
            "unique_components_connected": len(nodes),
            "is_fully_connected": is_fully_connected,
        },
    }

    logger.info(f"Extracted {len(connections)} connections from '{name}'")
    return result
