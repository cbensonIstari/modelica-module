"""ParseModelica function — parse a .mo file and extract full model structure."""

import json
import logging
from pathlib import Path
from typing import List

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from modelica_module.functions.base.function_io import Input, Output, OutputType
from modelica_module.functions.registry import register
from modelica_module.services.model_parser import parse_modelica_file

logger = logging.getLogger(__name__)


class ParseModelicaInput(BaseModel):
    """Input schema for ParseModelica."""

    input_model: Input[str] = Field(
        ...,
        description="The input Modelica .mo file to parse.",
    )

    model_config = ConfigDict(extra="allow")


def parse_modelica_fn(input_json: str, temp_dir: str) -> List[Output]:
    """Parse a Modelica .mo file and produce model structure JSON.

    :param input_json: JSON string containing the function inputs.
    :param temp_dir: Directory for storing output files.
    :return: List of output artifacts.
    """
    logger.info("Starting ParseModelica execution.")

    try:
        function_input = ParseModelicaInput.model_validate_json(input_json)
    except ValidationError as e:
        raise ValueError(f"Invalid input JSON for ParseModelica: {e}") from e

    input_path = Path(function_input.input_model.value)
    output_dir = Path(temp_dir)

    result = parse_modelica_file(str(input_path))

    # Write model structure JSON
    structure_path = output_dir / "model_structure.json"
    structure_path.write_text(json.dumps(result, indent=2), encoding="utf-8")

    # Write metadata
    metadata = {
        "function": "ParseModelica",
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
            name="model_structure_json",
            type=OutputType.FILE,
            path=str(structure_path),
        ),
        Output(
            name="metadata",
            type=OutputType.FILE,
            path=str(metadata_path),
        ),
    ]

    logger.info(f"ParseModelica complete: {result['model_name']}")
    return outputs


register("ParseModelica", parse_modelica_fn)
