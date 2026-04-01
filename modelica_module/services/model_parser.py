"""Parse Modelica .mo files via modelica-builder Model class.

Walks the ANTLR4-generated AST to extract model structure:
name, within clause, model type, extends clauses, experiment annotations,
components, parameters, connections, and equations.
"""

import logging
import os
from typing import Any, Dict, List, Optional

from modelica_builder.model import Model

logger = logging.getLogger(__name__)


def _get_composition(model: Model) -> Any:
    """Navigate AST to the Composition node."""
    tree = model._tree
    # tree -> Stored_definitionContext
    # children[0] may be Within_statementContext
    # Then Class_definitionContext -> Class_specifierContext -> Long_class_specifierContext -> CompositionContext
    class_def = None
    for child in tree.children:
        if type(child).__name__ == "Class_definitionContext":
            class_def = child
            break
    if class_def is None:
        return None

    class_spec = class_def.children[1]  # Class_specifierContext
    long_spec = class_spec.children[0]  # Long_class_specifierContext
    # Composition is at index 2 (after name and string_comment)
    for child in long_spec.children:
        if type(child).__name__ == "CompositionContext":
            return child
    return None


def _get_within_clause(model: Model) -> Optional[str]:
    """Extract the 'within' clause from the AST."""
    tree = model._tree
    for child in tree.children:
        if type(child).__name__ == "Within_statementContext":
            # within <Name> ;
            for sub in child.children:
                if type(sub).__name__ == "NameContext":
                    return sub.getText()
    return None


def _get_model_type(model: Model) -> str:
    """Extract the model type (model, block, connector, etc.)."""
    tree = model._tree
    for child in tree.children:
        if type(child).__name__ == "Class_definitionContext":
            prefixes = child.children[0]  # Class_prefixesContext
            return prefixes.getText().strip() or "model"
    return "model"


def _extract_extends(composition: Any) -> List[Dict[str, Any]]:
    """Extract extends clauses from the composition (design challenge HIGH #1)."""
    extends_list: List[Dict[str, Any]] = []
    if composition is None:
        return extends_list

    for child in composition.children:
        if type(child).__name__ == "Element_listContext":
            if child.children is None:
                continue
            for elem in child.children:
                if type(elem).__name__ != "ElementContext":
                    continue
                for sub in elem.children:
                    if type(sub).__name__ == "Extends_clauseContext":
                        base_name = ""
                        modifications: Dict[str, str] = {}
                        for ext_child in sub.children:
                            if type(ext_child).__name__ == "NameContext":
                                base_name = ext_child.getText()
                            elif type(ext_child).__name__ == "Class_modificationContext":
                                modifications = _extract_argument_list_mods(ext_child)
                        extends_list.append({
                            "base_class": base_name,
                            "modifications": modifications,
                        })
    return extends_list


def _extract_experiment_annotation(composition: Any) -> Optional[Dict[str, str]]:
    """Extract experiment() annotation data (design challenge HIGH #2)."""
    if composition is None:
        return None

    for child in composition.children:
        if type(child).__name__ == "Model_annotationContext":
            # AnnotationContext -> Class_modificationContext -> Argument_listContext
            annotation = child.children[0]  # AnnotationContext
            if len(annotation.children) < 2:
                continue
            class_mod = annotation.children[1]  # Class_modificationContext
            if len(class_mod.children) < 2:
                continue
            arg_list = class_mod.children[1]  # Argument_listContext
            for arg in arg_list.children:
                if type(arg).__name__ != "ArgumentContext":
                    continue
                emr = arg.children[0]  # Element_modification_or_replaceableContext
                em = emr.children[0]  # Element_modificationContext
                name = ""
                for em_child in em.children:
                    if type(em_child).__name__ == "NameContext":
                        name = em_child.getText()
                    elif type(em_child).__name__ == "ModificationContext" and name == "experiment":
                        # Found experiment(...) — extract its arguments
                        return _extract_experiment_args(em_child)
    return None


def _extract_experiment_args(modification: Any) -> Dict[str, str]:
    """Extract key=value pairs from experiment() modification."""
    result: Dict[str, str] = {}
    for child in modification.children:
        if type(child).__name__ == "Class_modificationContext":
            for sub in child.children:
                if type(sub).__name__ == "Argument_listContext":
                    for arg in sub.children:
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
                                # = expression
                                for mc in em_child.children:
                                    if type(mc).__name__ == "ExpressionContext":
                                        value = mc.getText()
                        if key:
                            result[key] = value
    return result


def _extract_argument_list_mods(class_mod: Any) -> Dict[str, str]:
    """Extract modifications from a Class_modificationContext."""
    mods: Dict[str, str] = {}
    for child in class_mod.children:
        if type(child).__name__ == "Argument_listContext":
            for arg in child.children:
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


def parse_modelica_file(file_path: str) -> Dict[str, Any]:
    """Parse a .mo file and return the full model structure.

    Args:
        file_path: Path to the Modelica .mo file.

    Returns:
        Dictionary containing the parsed model structure.

    Raises:
        FileNotFoundError: If the file does not exist.
        ValueError: If the file cannot be parsed.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Modelica file not found: {file_path}")

    try:
        model = Model(file_path)
    except Exception as e:
        raise ValueError(f"Failed to parse Modelica file '{file_path}': {e}") from e

    # Import extractors here to avoid circular imports
    from modelica_module.services.component_extractor import extract_components
    from modelica_module.services.connection_extractor import extract_connections
    from modelica_module.services.parameter_extractor import extract_parameters

    try:
        name = model.get_name()
    except Exception as e:
        raise ValueError(f"Failed to parse Modelica file '{file_path}': {e}") from e

    within = _get_within_clause(model)
    model_type = _get_model_type(model)
    composition = _get_composition(model)

    components = extract_components(file_path)
    connections = extract_connections(file_path)
    parameters = extract_parameters(file_path)
    extends = _extract_extends(composition)
    experiment = _extract_experiment_annotation(composition)

    # Extract raw equations text
    equations: List[str] = []
    if composition is not None:
        for child in composition.children:
            if type(child).__name__ == "Equation_sectionContext":
                for eq_child in child.children:
                    if type(eq_child).__name__ == "EquationContext":
                        eq_text = eq_child.getText()
                        # Remove trailing semicolon from getText
                        if eq_text.endswith(";"):
                            eq_text = eq_text[:-1]
                        equations.append(eq_text)

    source_file = os.path.basename(file_path)

    result: Dict[str, Any] = {
        "source_file": source_file,
        "model_name": name,
        "within_clause": within,
        "model_type": model_type,
        "extends": extends,
        "components": components.get("components", []),
        "parameters": parameters.get("parameters", []),
        "connections": connections.get("connections", []),
        "equations": equations,
        "statistics": {
            "num_components": len(components.get("components", [])),
            "num_parameters": len(parameters.get("parameters", [])),
            "num_connections": len(connections.get("connections", [])),
            "num_equations": len(equations),
        },
    }

    if experiment is not None:
        result["experiment_annotation"] = experiment

    if extends:
        result["statistics"]["num_extends"] = len(extends)

    logger.info(
        f"Parsed '{source_file}': {result['statistics']['num_components']} components, "
        f"{result['statistics']['num_parameters']} parameters, "
        f"{result['statistics']['num_connections']} connections"
    )

    return result
