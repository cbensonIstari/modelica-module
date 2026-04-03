"""Istari functions for the modelica module.

Uses explicit imports instead of pkgutil auto-discovery (PyInstaller breaks pkgutil.iter_modules).
"""

# Explicit imports — register all functions
from modelica_module.functions import (  # noqa: F401
    compare_models,
    extract_components,
    extract_connections,
    extract_parameters,
    parse_modelica,
    plot_component_tree,
)
from modelica_module.functions.registry import FUNCTIONS

__all__ = ["FUNCTIONS"]
