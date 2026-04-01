"""ExtractComponents function — extract component declarations from a .mo file."""

import json
import logging
from pathlib import Path
from typing import List

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from modelica_module.functions.base.function_io import Input, Output, OutputType
from modelica_module.functions.registry import register
from modelica_module.services.component_extractor import extract_components

logger = logging.getLogger(__name__)


class ExtractComponentsInput(BaseModel):
    """Input schema for ExtractComponents."""

    input_model: Input[str] = Field(
        ...,
        description="The input Modelica .mo file.",
    )

    model_config = ConfigDict(extra="allow")


def extract_components_fn(input_json: str, temp_dir: str) -> List[Output]:
    """Extract component declarations from a Modelica .mo file.

    :param input_json: JSON string containing the function inputs.
    :param temp_dir: Directory for storing output files.
    :return: List of output artifacts.
    """
    logger.info("Starting ExtractComponents execution.")

    try:
        function_input = ExtractComponentsInput.model_validate_json(input_json)
    except ValidationError as e:
        raise ValueError(f"Invalid input JSON for ExtractComponents: {e}") from e

    input_path = Path(function_input.input_model.value)
    output_dir = Path(temp_dir)

    result = extract_components(str(input_path))

    # Write components JSON
    components_path = output_dir / "components.json"
    components_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    # Write metadata
    metadata = {
        "function": "ExtractComponents",
        "source_file": result["source_file"],
        "model_name": result["model_name"],
        "statistics": result["statistics"],
        "tool": "modelica-builder",
        "tool_version": "0.7",
    }
    metadata_path = output_dir / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    outputs: List[Output] = [
        Output(
            name="components_json",
            type=OutputType.FILE,
            path=str(components_path),
        ),
        Output(
            name="metadata",
            type=OutputType.FILE,
            path=str(metadata_path),
        ),
    ]

    logger.info(f"ExtractComponents complete: {result['statistics']['total_components']} components")
    return outputs


register("ExtractComponents", extract_components_fn)
