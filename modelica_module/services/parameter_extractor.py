"""Extract parameter declarations from Modelica .mo files by walking the AST."""

import logging
import os
import re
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


def _extract_unit_from_description(description: str) -> str:
    """Extract unit from description string like 'Resistance [Ohm]'."""
    match = re.search(r"\[([^\]]+)\]", description)
    if match:
        return match.group(1)
    return ""


def extract_parameters(file_path: str) -> Dict[str, Any]:
    """Extract all parameter declarations from a Modelica model.

    Args:
        file_path: Path to the .mo file.

    Returns:
        Dictionary with parameters list and statistics.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Modelica file not found: {file_path}")

    try:
        model = Model(file_path)
    except Exception as e:
        raise ValueError(f"Failed to parse Modelica file '{file_path}': {e}") from e

    name = model.get_name()
    composition = _get_composition(model)

    parameters: List[Dict[str, Any]] = []

    if composition is not None:
        for child in composition.children:
            if type(child).__name__ != "Element_listContext":
                continue
            if child.children is None:
                continue
            for elem in child.children:
                if type(elem).__name__ != "ElementContext":
                    continue
                for sub in elem.children:
                    if type(sub).__name__ != "Component_clauseContext":
                        continue

                    # Check for parameter prefix
                    type_prefix = sub.children[0]  # Type_prefixContext
                    prefix_text = type_prefix.getText().strip()
                    if "parameter" not in prefix_text:
                        continue

                    # Get the type specifier
                    type_spec = sub.children[1]  # Type_specifierContext
                    param_type = type_spec.getText()

                    # Get component list
                    comp_list = sub.children[2]  # Component_listContext
                    for comp_decl in comp_list.children:
                        if type(comp_decl).__name__ != "Component_declarationContext":
                            continue

                        declaration = comp_decl.children[0]  # DeclarationContext
                        param_name = declaration.children[0].getText()

                        # Extract default value from modification
                        default_value = ""
                        for decl_child in declaration.children:
                            if type(decl_child).__name__ == "ModificationContext":
                                for mod_child in decl_child.children:
                                    if type(mod_child).__name__ == "ExpressionContext":
                                        default_value = mod_child.getText()

                        # Get description from comment
                        description = ""
                        if len(comp_decl.children) > 1:
                            comment = comp_decl.children[1]  # CommentContext
                            for cc in comment.children:
                                if type(cc).__name__ == "String_commentContext":
                                    text = cc.getText()
                                    if text.startswith('"') and text.endswith('"'):
                                        text = text[1:-1]
                                    description = text

                        unit = _extract_unit_from_description(description)

                        parameters.append({
                            "name": param_name,
                            "type": param_type,
                            "default_value": default_value,
                            "unit": unit,
                            "description": description,
                        })

    # Compute statistics
    by_type: Dict[str, int] = {}
    for p in parameters:
        by_type[p["type"]] = by_type.get(p["type"], 0) + 1

    all_have_defaults = all(p["default_value"] != "" for p in parameters) if parameters else True

    result = {
        "source_file": os.path.basename(file_path),
        "model_name": name,
        "parameters": parameters,
        "statistics": {
            "total_parameters": len(parameters),
            "by_type": by_type,
            "all_have_defaults": all_have_defaults,
        },
    }

    logger.info(f"Extracted {len(parameters)} parameters from '{name}'")
    return result
