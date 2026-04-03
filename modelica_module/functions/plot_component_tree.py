"""PlotComponentTree function — visualize Modelica component hierarchy as a PNG tree diagram."""

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from modelica_module.functions.base.function_io import Input, Output, OutputType
from modelica_module.functions.registry import register
from modelica_module.services.model_parser import parse_modelica_file

logger = logging.getLogger(__name__)


class PlotComponentTreeInput(BaseModel):
    """Input schema for PlotComponentTree."""

    input_model: Input[str] = Field(
        ...,
        description="The input Modelica .mo file to visualize.",
    )

    model_config = ConfigDict(extra="allow")


def _draw_tree(
    ax: plt.Axes,
    model_name: str,
    components: List[Dict[str, Any]],
    parameters: List[Dict[str, Any]],
) -> None:
    """Draw a hierarchical tree diagram using matplotlib text and lines.

    Root model at top, components as children below, parameters annotated.
    """
    if not components and not parameters:
        ax.text(
            0.5, 0.5, f"{model_name}\n(empty model — no components)",
            transform=ax.transAxes, ha="center", va="center", fontsize=14,
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#e0e0e0"),
        )
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        return

    # Layout: root at top center, children spread horizontally below
    n_children = len(components)
    y_root = 0.85
    y_child = 0.45
    y_param = 0.15

    # Draw root node
    ax.text(
        0.5, y_root, model_name,
        ha="center", va="center", fontsize=14, fontweight="bold",
        bbox=dict(boxstyle="round,pad=0.4", facecolor="#4a90d9", edgecolor="#2c5f8a", alpha=0.9),
        color="white",
    )

    if n_children > 0:
        # Calculate x positions for children
        if n_children == 1:
            x_positions = [0.5]
        else:
            margin = 0.1
            x_positions = [
                margin + i * (1.0 - 2 * margin) / (n_children - 1)
                for i in range(n_children)
            ]

        for i, comp in enumerate(components):
            x = x_positions[i]
            # Draw connecting line from root to child
            ax.plot([0.5, x], [y_root - 0.05, y_child + 0.04], color="#666666", linewidth=1.2)
            # Draw child node
            label = f"{comp['name']}\n({comp['type'].rsplit('.', 1)[-1]})"
            ax.text(
                x, y_child, label,
                ha="center", va="center", fontsize=9,
                bbox=dict(boxstyle="round,pad=0.3", facecolor="#7bc47f", edgecolor="#4a8a4e", alpha=0.85),
            )

    # Draw parameters summary at bottom
    if parameters:
        param_text = "Parameters: " + ", ".join(
            f"{p['name']}={p.get('default_value', '?')}" for p in parameters[:6]
        )
        if len(parameters) > 6:
            param_text += f" (+{len(parameters) - 6} more)"
        ax.text(
            0.5, y_param, param_text,
            ha="center", va="center", fontsize=8, style="italic",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="#f0e68c", edgecolor="#bdb76b", alpha=0.7),
        )

    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")


def plot_component_tree(input_json: str, temp_dir: str) -> List[Output]:
    """Parse a Modelica .mo file and produce a PNG component tree diagram.

    :param input_json: JSON string containing the function inputs.
    :param temp_dir: Directory for storing output files.
    :return: List of output artifacts.
    """
    logger.info("Starting PlotComponentTree execution.")

    try:
        function_input = PlotComponentTreeInput.model_validate_json(input_json)
    except ValidationError as e:
        raise ValueError(f"Invalid input JSON for PlotComponentTree: {e}") from e

    input_path = Path(function_input.input_model.value)
    output_dir = Path(temp_dir)

    # Parse the model
    result = parse_modelica_file(str(input_path))

    model_name = result["model_name"]
    components = result.get("components", [])
    parameters = result.get("parameters", [])
    stats = result["statistics"]

    # Create plot
    fig, ax = plt.subplots(1, 1, figsize=(10, 7))
    _draw_tree(ax, model_name, components, parameters)

    n_components = stats["num_components"]
    n_parameters = stats["num_parameters"]
    fig.suptitle(
        f"Modelica Model: {n_components} components, {n_parameters} parameters",
        fontsize=13, y=0.98,
    )
    fig.tight_layout(rect=[0, 0, 1, 0.95])

    # Save plot
    plot_path = output_dir / "component_tree.png"
    fig.savefig(str(plot_path), dpi=200, bbox_inches="tight")
    plt.close(fig)
    logger.info(f"Saved component tree to {plot_path}")

    # Write metadata
    metadata = {
        "function": "PlotComponentTree",
        "source_file": result["source_file"],
        "model_name": model_name,
        "statistics": stats,
        "output_format": "PNG",
        "output_dpi": 200,
        "tool": "modelica-builder",
        "tool_version": "0.7",
    }
    metadata_path = output_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    outputs: List[Output] = [
        Output(
            name="component_tree_png",
            type=OutputType.FILE,
            path=str(plot_path),
        ),
        Output(
            name="metadata",
            type=OutputType.FILE,
            path=str(metadata_path),
        ),
    ]

    logger.info(f"PlotComponentTree complete: {model_name}")
    return outputs


register("PlotComponentTree", plot_component_tree)
