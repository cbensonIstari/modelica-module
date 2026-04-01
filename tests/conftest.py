"""Test fixtures for modelica-module tests."""

import os

import pytest

TEST_INPUTS_DIR = os.path.join(os.path.dirname(__file__), "test_inputs")


@pytest.fixture
def dc_motor_path():
    """Path to the DC motor test fixture."""
    return os.path.join(TEST_INPUTS_DIR, "dc_motor.mo")


@pytest.fixture
def spring_mass_damper_path():
    """Path to the spring-mass-damper test fixture."""
    return os.path.join(TEST_INPUTS_DIR, "spring_mass_damper.mo")


@pytest.fixture
def dc_motor_v2_path():
    """Path to the modified DC motor test fixture."""
    return os.path.join(TEST_INPUTS_DIR, "dc_motor_v2.mo")


@pytest.fixture
def empty_model_path():
    """Path to the empty model test fixture."""
    return os.path.join(TEST_INPUTS_DIR, "empty_model.mo")


@pytest.fixture
def extended_model_path():
    """Path to the extended model test fixture."""
    return os.path.join(TEST_INPUTS_DIR, "extended_model.mo")


@pytest.fixture
def temp_dir(tmp_path):
    """Temporary directory for output files."""
    return str(tmp_path)
