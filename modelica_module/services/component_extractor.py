"""Extract component declarations from Modelica .mo files by walking the AST."""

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


def _extract_modifications(declaration: Any) -> Dict[str, str]:
    """Extract modifications from a DeclarationContext (e.g., resistor(R=R))."""
    mods: Dict[str, str] = {}
    for child in declaration.children:
        if type(child).__name__ == "ModificationContext":
            for mod_child in child.children:
                if type(mod_child).__name__ == "Class_modificationContext":
                    for cm_child in mod_child.children:
                        if type(cm_child).__name__ == "Argument_listContext":
                            for arg in cm_child.children:
                                if type(arg).__name__ != "ArgumentContext":
                                    continue
                                emr = arg.children[0]
                                em = emr.children[0]
                                key = ""
                                value = ""
                                for em_child in em.children:
                                    if type(em_child).__name__ == "NameContext":
                                        key = em_child.getText()
                                    elif type(em_child).__name__ == "ModificationContext":
                                        for mc in em_child.children:
                                            if type(mc).__name__ == "ExpressionContext":
                                                value = mc.getText()
                                if key:
                                    mods[key] = value
    return mods


def _extract_description(comment: Any) -> str:
    """Extract description string from a CommentContext."""
    if comment is None:
        return ""
    for child in comment.children:
        if type(child).__name__ == "String_commentContext":
            text = child.getText()
            # Strip surrounding quotes
            if text.startswith('"') and text.endswith('"'):
                text = text[1:-1]
            return text
    return ""


def extract_components(file_path: str) -> Dict[str, Any]:
    """Extract all component declarations from a Modelica model.

    Args:
        file_path: Path to the .mo file.

    Returns:
        Dictionary with components list and statistics.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Modelica file not found: {file_path}")

    try:
        model = Model(file_path)
    except Exception as e:
        raise ValueError(f"Failed to parse Modelica file '{file_path}': {e}") from e

    name = model.get_name()
    composition = _get_composition(model)

    components: List[Dict[str, Any]] = []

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

                    # Check type prefix — skip parameter/constant declarations
                    type_prefix = sub.children[0]  # Type_prefixContext
                    prefix_text = type_prefix.getText().strip()
                    if "parameter" in prefix_text or "constant" in prefix_text:
                        continue

                    # Get the type specifier
                    type_spec = sub.children[1]  # Type_specifierContext
                    comp_type = type_spec.getText()

                    # Get component list
                    comp_list = sub.children[2]  # Component_listContext
                    for comp_decl in comp_list.children:
                        if type(comp_decl).__name__ != "Component_declarationContext":
                            continue

                        declaration = comp_decl.children[0]  # DeclarationContext
                        comp_name = declaration.children[0].getText()  # TerminalNodeImpl (name)
                        modifications = _extract_modifications(declaration)

                        # Get comment/description
                        description = ""
                        if len(comp_decl.children) > 1:
                            description = _extract_description(comp_decl.children[1])

                        # Check replaceable and visibility
                        is_replaceable = "replaceable" in prefix_text
                        # Public vs protected: check if in protected section
                        visibility = "public"

                        components.append({
                            "type": comp_type,
                            "name": comp_name,
                            "modifications": modifications,
                            "description": description,
                            "is_replaceable": is_replaceable,
                            "visibility": visibility,
                        })

    # Compute statistics
    unique_types = list(set(c["type"] for c in components))
    by_package: Dict[str, int] = {}
    for c in components:
        parts = c["type"].rsplit(".", 1)
        pkg = parts[0] if len(parts) > 1 else "(unqualified)"
        by_package[pkg] = by_package.get(pkg, 0) + 1

    result = {
        "source_file": os.path.basename(file_path),
        "model_name": name,
        "components": components,
        "statistics": {
            "total_components": len(components),
            "unique_types": len(unique_types),
            "by_package": by_package,
        },
    }

    logger.info(f"Extracted {len(components)} components from '{name}'")
    return result
