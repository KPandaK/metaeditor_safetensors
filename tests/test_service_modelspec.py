"""
Tests for ModelSpec compliance
==============================

The compliance status names every required or recommended field that is
missing or invalid.
"""

from metaeditor_safetensors.models.metadata import Metadata
from metaeditor_safetensors.models.modelspec import ComplianceLevel, ModelSpec
from metaeditor_safetensors.services.modelspec_service import ModelSpecService
from metaeditor_safetensors.services.utility import ModelType

HASH = "0x" + "ab" * 32

COMPLETE_IMAGE_MODEL = {
    "modelspec.sai_model_spec": "1.0.0",
    "modelspec.architecture": "stable-diffusion-xl-v1-base",
    "modelspec.implementation": "sgm",
    "modelspec.title": "My Model",
    "modelspec.resolution": "1024x1024",
    "modelspec.description": "A model",
    "modelspec.author": "Me",
    "modelspec.date": "2024-01-01",
    "modelspec.hash_sha256": HASH,
    "custom.key": "ignored",
}


def compliance(metadata):
    model = Metadata()
    model.load_data(metadata)
    return ModelSpecService(model).get_compliance_result()


def test_complete_metadata_is_compliant():
    """verifies: PRD-METAEDITOR-R08"""
    result = compliance(COMPLETE_IMAGE_MODEL)

    assert result.level == ComplianceLevel.COMPLIANT
    assert result.model_category == ModelType.IMAGE_GENERATION
    assert result.missing_must_fields == []
    assert result.missing_should_fields == []
    assert result.invalid_fields == {}


def test_names_each_missing_required_and_recommended_field():
    """verifies: PRD-METAEDITOR-R08"""
    metadata = dict(COMPLETE_IMAGE_MODEL)
    for key in (
        "modelspec.implementation",
        "modelspec.resolution",
        "modelspec.description",
        "modelspec.author",
        "modelspec.date",
        "modelspec.hash_sha256",
    ):
        del metadata[key]

    result = compliance(metadata)

    assert result.level == ComplianceLevel.PARTIAL
    assert result.missing_must_fields == [
        "modelspec.implementation",
        "modelspec.resolution",
    ]
    assert result.missing_should_fields == [
        "modelspec.description",
        "modelspec.author",
        "modelspec.date",
        "modelspec.hash_sha256",
    ]
    details = "\n".join(result.details)
    for name in ("implementation", "resolution", "description", "author", "date"):
        assert f"• {name}" in details
    assert "hash_sha256" in details


def test_names_invalid_fields_instead_of_failing():
    """verifies: PRD-METAEDITOR-R08"""
    metadata = dict(COMPLETE_IMAGE_MODEL)
    metadata["modelspec.hash_sha256"] = "not-a-hash"
    metadata["modelspec.resolution"] = "big"

    result = compliance(metadata)

    assert set(result.invalid_fields) == {
        "modelspec.hash_sha256",
        "modelspec.resolution",
    }
    # An invalid required field means the file is not fully compliant
    assert result.level == ComplianceLevel.PARTIAL
    assert result.summary != "Validation Error"
    assert any("hash_sha256:" in line for line in result.details)


def test_empty_metadata_is_not_compliant():
    """verifies: PRD-METAEDITOR-R08"""
    result = compliance({})

    assert result.level == ComplianceLevel.NON_COMPLIANT
    assert set(result.missing_must_fields) == {
        "modelspec.sai_model_spec",
        "modelspec.architecture",
        "modelspec.implementation",
        "modelspec.title",
    }


def test_text_model_requires_data_format():
    metadata = {
        "modelspec.architecture": "llama-2",
        "modelspec.data_format": "fp16",
    }
    spec, invalid = ModelSpec.from_raw_metadata(metadata)

    result = spec.analyze_compliance(ModelType.TEXT_PREDICTION, invalid)

    assert "modelspec.data_format" not in result.missing_must_fields
    assert "modelspec.resolution" not in result.missing_must_fields
