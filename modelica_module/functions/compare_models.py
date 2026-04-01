"""CompareModels function — compare two Modelica models for differences."""

import json
import logging
from pathlib import Path
from typing import List

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from modelica_module.functions.base.function_io import Input, Output, OutputType
from modelica_module.functions.registry import register
from modelica_module.services.model_comparator import compare_models

logger = logging.getLogger(__name__)


class CompareModelsInput(BaseModel):
    """Input schema for CompareModels.

    Uses multi-model pattern: both inputs are user_model type.
    """

    input_model: Input[str] = Field(
        ...,
        description="The first Modelica .mo file (baseline).",
    )
    second_model: Input[str] = Field(
        ...,
        description="The second Modelica .mo file (comparison).",
    )

    model_config = ConfigDict(extra="allow")


def compare_models_fn(input_json: str, temp_dir: str) -> List[Output]:
    """Compare two Modelica models and identify differences.

    :param input_json: JSON string containing the function inputs.
    :param temp_dir: Directory for storing output files.
    :return: List of output artifacts.
    """
    logger.info("Starting CompareModels execution.")

    try:
        function_input = CompareModelsInput.model_validate_json(input_json)
    except ValidationError as e:
        raise ValueError(f"Invalid input JSON for CompareModels: {e}") from e

    path_a = function_input.input_model.value
    path_b = function_input.second_model.value
    output_dir = Path(temp_dir)

    result = compare_models(path_a, path_b)

    # Write comparison JSON
    comparison_path = output_dir / "comparison.json"
    comparison_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    # Write metadata
    metadata = {
        "function": "CompareModels",
        "model_a": result["model_a"],
        "model_b": result["model_b"],
        "summary": result["summary"],
        "tool": "modelica-builder",
        "tool_version": "0.7",
    }
    metadata_path = output_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    outputs: List[Output] = [
        Output(
            name="comparison_json",
            type=OutputType.FILE,
            path=str(comparison_path),
        ),
        Output(
            name="metadata",
            type=OutputType.FILE,
            path=str(metadata_path),
        ),
    ]

    logger.info(f"CompareModels complete: {result['summary']['total_changes']} changes")
    return outputs


register("CompareModels", compare_models_fn)
