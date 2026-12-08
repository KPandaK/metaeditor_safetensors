import datetime
from enum import Enum
from typing import (
    Annotated,
    Any,
    Dict,
    List,
    Optional,
    Set,
    get_args,
    get_origin,
    get_type_hints,
)

from pydantic import BaseModel, Field, ValidationError, field_validator

from ..services.utility import ModelType


class ComplianceLevel(Enum):
    COMPLIANT = "compliant"
    PARTIAL = "partial"
    NON_COMPLIANT = "non_compliant"


class FieldRequirement(Enum):
    MUST = "must"
    SHOULD = "should"
    CAN = "can"


class FieldCategory(Enum):
    GENERAL = 0
    IMAGE_GENERATION = 1
    TEXT_PREDICTION = 2


class FieldMeta:
    def __init__(
        self,
        requirement: FieldRequirement,
        category: FieldCategory = FieldCategory.GENERAL,
    ):
        self.requirement = requirement
        self.category = category


class ComplianceResult(BaseModel):
    level: ComplianceLevel
    missing_must_fields: List[str]
    missing_should_fields: List[str]
    invalid_fields: Dict[str, str] = {}
    present_fields: Set[str]
    model_category: ModelType
    summary: str
    details: List[str]


class ModelSpec(BaseModel):
    class Config:
        # Allow extra fields but don't validate them (for unknown modelspec fields)
        extra = "allow"
        # Use field aliases to map to actual metadata keys (Pydantic V2)
        populate_by_name = True

    sai_model_spec: Annotated[Optional[str], FieldMeta(FieldRequirement.MUST)] = Field(
        None,
        alias="modelspec.sai_model_spec",
        description="ModelSpec version (e.g., 1.0.0)",
    )
    architecture: Annotated[Optional[str], FieldMeta(FieldRequirement.MUST)] = Field(
        None,
        alias="modelspec.architecture",
        description="Model architecture (e.g., stable-diffusion-v1, llama-2)",
    )
    implementation: Annotated[Optional[str], FieldMeta(FieldRequirement.MUST)] = Field(
        None,
        alias="modelspec.implementation",
        description="Implementation framework (e.g., diffusers, transformers)",
    )
    title: Annotated[Optional[str], FieldMeta(FieldRequirement.MUST)] = Field(
        None, alias="modelspec.title"
    )
    description: Annotated[Optional[str], FieldMeta(FieldRequirement.SHOULD)] = Field(
        None,
        alias="modelspec.description",
    )
    author: Annotated[Optional[str], FieldMeta(FieldRequirement.SHOULD)] = Field(
        None, alias="modelspec.author"
    )
    date: Annotated[Optional[str], FieldMeta(FieldRequirement.SHOULD)] = Field(
        None, alias="modelspec.date"
    )
    hash_sha256: Annotated[Optional[str], FieldMeta(FieldRequirement.SHOULD)] = Field(
        None,
        alias="modelspec.hash_sha256",
    )
    license: Annotated[Optional[str], FieldMeta(FieldRequirement.CAN)] = Field(
        None, alias="modelspec.license"
    )
    usage_hint: Annotated[Optional[str], FieldMeta(FieldRequirement.CAN)] = Field(
        None,
        alias="modelspec.usage_hint",
    )
    tags: Annotated[Optional[str], FieldMeta(FieldRequirement.CAN)] = Field(
        None, alias="modelspec.tags"
    )
    merged_from: Annotated[Optional[str], FieldMeta(FieldRequirement.CAN)] = Field(
        None, alias="modelspec.merged_from"
    )
    thumbnail: Annotated[Optional[str], FieldMeta(FieldRequirement.CAN)] = Field(
        None, alias="modelspec.thumbnail"
    )
    implementation_version: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN)
    ] = Field(
        None,
        alias="modelspec.implementation_version",
        description="Implementation version requirement",
    )

    # === Image Generation Fields ===
    resolution: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.resolution",
        description="Base resolution (e.g., 512x512, 1024x1024)",
    )
    trigger_phrase: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.trigger_phrase",
        description="Activation phrase for LoRA/embeddings (leave empty if not needed)",
    )
    prediction_type: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.prediction_type",
        description="Prediction type, e.g. v or epsilon",
    )
    timestep_range: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.timestep_range",
        description="Timestep range (e.g., 0,999)",
    )
    encoder_layer: Annotated[
        Optional[int], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.encoder_layer",
        ge=1,
        description="Encoder layer for clip skip",
    )
    preprocessor: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.preprocessor",
        description="Preprocessor type for ControlNet",
    )
    is_negative_embedding: Annotated[
        Optional[bool], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None,
        alias="modelspec.is_negative_embedding",
        description="For negative prompt embeddings",
    )
    unet_dtype: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None, alias="modelspec.unet_dtype", description="UNet data type requirements"
    )
    vae_dtype: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.IMAGE_GENERATION)
    ] = Field(
        None, alias="modelspec.vae_dtype", description="VAE data type requirements"
    )

    # === Text Prediction Fields ===
    data_format: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.TEXT_PREDICTION)
    ] = Field(
        None,
        alias="modelspec.data_format",
        description="Data format (e.g., fp16, gptq-4bit)",
    )
    format_type: Annotated[
        Optional[str],
        FieldMeta(FieldRequirement.SHOULD, FieldCategory.TEXT_PREDICTION),
    ] = Field(
        None,
        alias="modelspec.format_type",
        description="Format type (chat, writing, code, etc.)",
    )
    language: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.TEXT_PREDICTION)
    ] = Field(
        None,
        alias="modelspec.language",
        description="Primary language(s) (comma-separated)",
    )
    format_template: Annotated[
        Optional[str], FieldMeta(FieldRequirement.CAN, FieldCategory.TEXT_PREDICTION)
    ] = Field(
        None,
        alias="modelspec.format_template",
        description="Chat format template with placeholders",
    )

    @field_validator("hash_sha256")
    @classmethod
    def validate_hash_format(cls, v):
        if v is not None:
            import re

            if not re.match(r"^0x[a-f0-9]{64}$", v):
                raise ValueError(
                    "Hash must be in format 0x followed by 64 hex characters"
                )
        return v

    @field_validator("resolution")
    @classmethod
    def validate_resolution_format(cls, v):
        if v is not None:
            import re

            if not re.match(r"^\d+x\d+$", v):
                raise ValueError(
                    "Resolution must be in format WIDTHxHEIGHT (e.g., 512x512)"
                )
        return v

    @field_validator("timestep_range")
    @classmethod
    def validate_timestep_range(cls, v):
        if v is not None:
            import re

            if not re.match(r"^\d+,\d+$", v):
                raise ValueError(
                    "Timestep range must be in format MIN,MAX (e.g., 0,999)"
                )
        return v

    @field_validator("thumbnail")
    @classmethod
    def validate_thumbnail_format(cls, v):
        if v is not None:
            import re

            if not re.match(r"^data:image/[^;]+;base64,", v):
                raise ValueError(
                    "Thumbnail must be a valid data URI (data:image/...;base64,...)"
                )
        return v

    @field_validator("date", mode="before")
    @classmethod
    def validate_date_format(cls, v: Optional[str]):
        if v is None:
            return v
        if not isinstance(v, str):
            raise ValueError("Date must be in ISO 8601 format (YYYY-MM-DD...)")
        try:
            # allow both date-only and datetime strings
            if v.endswith("Z"):
                v = v[:-1] + "+00:00"
            date_obj = datetime.datetime.fromisoformat(v)
        except ValueError as exc:
            raise ValueError("Date must be in ISO 8601 format (YYYY-MM-DD...)") from exc
        return date_obj.isoformat()

    @classmethod
    def get_all_field_placeholders(cls) -> Dict[str, str]:
        return {
            field_name: field_info.description or ""
            for field_name, field_info in cls.model_fields.items()
            if field_info.description
        }

    @classmethod
    def field_keys(cls) -> frozenset[str]:
        """The metadata keys ModelSpec 1.0.1 defines; any other is a custom field."""
        return frozenset(
            field_info.alias or f"modelspec.{field_name}"
            for field_name, field_info in cls.model_fields.items()
        )

    @classmethod
    def get_required_fields(
        cls, requirement: FieldRequirement, category: ModelType
    ) -> List[str]:
        """Metadata keys at this requirement level for this model type.

        Follows ModelSpec 1.0.1: fields for one model type count only when
        that type is detected.
        """
        relevant_category = {
            ModelType.IMAGE_GENERATION: FieldCategory.IMAGE_GENERATION,
            ModelType.TEXT_PREDICTION: FieldCategory.TEXT_PREDICTION,
        }.get(category)

        field_list = []
        type_hints = get_type_hints(cls, include_extras=True)
        model_fields = cls.model_fields

        for field_name, field_type in type_hints.items():
            if (
                field_name not in model_fields
                or get_origin(field_type) is not Annotated
            ):
                continue
            for arg in get_args(field_type)[1:]:
                if isinstance(arg, FieldMeta):
                    if arg.requirement == requirement and (
                        arg.category == FieldCategory.GENERAL
                        or arg.category == relevant_category
                    ):
                        alias = model_fields[field_name].alias
                        field_list.append(alias or f"modelspec.{field_name}")
                    break

        # Fields the ModelSpec requires only for one model type
        if requirement == FieldRequirement.MUST:
            if category == ModelType.IMAGE_GENERATION:
                field_list.append("modelspec.resolution")
            elif category == ModelType.TEXT_PREDICTION:
                field_list.append("modelspec.data_format")

        return field_list

    def get_present_fields(self) -> Set[str]:
        present = set()
        fields = type(self).model_fields.items()
        for field_name, field_info in fields:
            value = getattr(self, field_name)
            if value is not None and value != "":
                # Use the alias (actual metadata key) if available
                key = field_info.alias or f"modelspec.{field_name}"
                present.add(key)
        return present

    def analyze_compliance(
        self,
        category: ModelType = ModelType.UNKNOWN,
        invalid_fields: Optional[Dict[str, str]] = None,
    ) -> ComplianceResult:
        invalid = dict(invalid_fields or {})
        present_fields = self.get_present_fields()

        must_fields = self.get_required_fields(FieldRequirement.MUST, category)
        should_fields = self.get_required_fields(FieldRequirement.SHOULD, category)

        def missing(fields: List[str]) -> List[str]:
            return [f for f in fields if f not in present_fields and f not in invalid]

        missing_must = missing(must_fields)
        missing_should = missing(should_fields)
        failing_must = [f for f in must_fields if f not in present_fields]

        # Determine compliance level from the required fields
        if not failing_must:
            level = ComplianceLevel.COMPLIANT
        elif len(failing_must) < len(must_fields):
            level = ComplianceLevel.PARTIAL
        else:
            level = ComplianceLevel.NON_COMPLIANT

        summary, details = self._generate_summary_and_details(
            level, failing_must, missing_must, missing_should, invalid, present_fields
        )

        return ComplianceResult(
            level=level,
            missing_must_fields=missing_must,
            missing_should_fields=missing_should,
            invalid_fields=invalid,
            present_fields=present_fields,
            model_category=category,
            summary=summary,
            details=details,
        )

    def _generate_summary_and_details(
        self,
        level: ComplianceLevel,
        failing_must: List[str],
        missing_must: List[str],
        missing_should: List[str],
        invalid: Dict[str, str],
        present: Set[str],
    ) -> tuple[str, List[str]]:
        """Generate a summary and details naming every field to fix."""
        details = []

        if level == ComplianceLevel.COMPLIANT:
            summary = "ModelSpec Compliant"
            details.append("All required fields are present.")
        elif level == ComplianceLevel.PARTIAL:
            summary = f"Partially Compliant ({len(failing_must)} to fix)"
            details.append(f"{len(failing_must)} required field(s) to fix.")
        else:
            summary = f"Non-Compliant ({len(failing_must)} to fix)"
            details.append("Missing critical required fields.")

        def name(field: str) -> str:
            return field.replace("modelspec.", "")

        if missing_must:
            details.append("Missing required fields:")
            details.extend(f"  • {name(f)}" for f in missing_must)

        if invalid:
            details.append("Invalid fields:")
            details.extend(f"  • {name(f)}: {msg}" for f, msg in invalid.items())

        if missing_should:
            details.append("Missing recommended fields:")
            details.extend(f"  • {name(f)}" for f in missing_should)

        details.append(f"Present: {len(present)} ModelSpec field(s)")

        return summary, details

    @classmethod
    def from_raw_metadata(
        cls, metadata: Dict[str, Any]
    ) -> tuple["ModelSpec", Dict[str, str]]:
        """Build a ModelSpec from the metadata's ModelSpec fields.

        Returns it with the fields whose values are invalid, keyed by metadata
        key with the reason; those fields are left out of the ModelSpec.
        """
        modelspec_data = {
            key: value
            for key, value in metadata.items()
            if key.startswith("modelspec.")
        }
        invalid: Dict[str, str] = {}

        while True:
            try:
                return cls(**modelspec_data), invalid
            except ValidationError as exc:
                bad = {}
                for error in exc.errors():
                    loc = error.get("loc") or ("",)
                    key = str(loc[0])
                    if key in modelspec_data:
                        bad[key] = error["msg"].removeprefix("Value error, ")
                if not bad:
                    raise ValueError(f"Invalid ModelSpec data: {exc}") from exc
                invalid.update(bad)
                for key in bad:
                    del modelspec_data[key]
