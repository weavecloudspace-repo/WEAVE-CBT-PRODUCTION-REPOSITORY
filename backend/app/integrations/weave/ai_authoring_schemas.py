"""Typed Weave Cloud transport contracts for CBT AI question authoring."""

from __future__ import annotations

import base64
import binascii
import hashlib
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AIQuestionType = Literal["single_choice", "multiple_choice"]
AIQuestionDifficulty = Literal["easy", "medium", "difficult"]
AIVisualMode = Literal["text_only", "auto"]

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_BASE64_LENGTH = ((MAX_IMAGE_BYTES + 2) // 3) * 4
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp"}


class WeaveAIQuestionSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)


class AIImagePayload(WeaveAIQuestionSchema):
    content_type: str = Field(min_length=1, max_length=100)
    data_base64: str = Field(min_length=1, max_length=MAX_IMAGE_BASE64_LENGTH)
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    alt_text: str | None = Field(default=None, max_length=2_000)
    source: Literal["search", "generated"] | None = None
    source_url: str | None = None
    creator: str | None = None
    attribution_text: str | None = None
    license_name: str | None = None
    license_url: str | None = None

    @field_validator("content_type")
    @classmethod
    def validate_content_type(cls, value: str) -> str:
        value = value.casefold()
        if value not in ALLOWED_IMAGE_TYPES:
            raise ValueError("Unsupported image content type")
        return value

    @field_validator("sha256")
    @classmethod
    def normalize_sha256(cls, value: str) -> str:
        return value.casefold()

    @model_validator(mode="after")
    def validate_binary_transport(self):
        try:
            decoded = base64.b64decode(self.data_base64, validate=True)
        except (binascii.Error, ValueError, TypeError) as exc:
            raise ValueError(
                "data_base64 must contain valid Base64 image data"
            ) from exc
        if not decoded or len(decoded) > MAX_IMAGE_BYTES:
            raise ValueError("Image payload exceeds the maximum allowed size")
        if hashlib.sha256(decoded).hexdigest() != self.sha256:
            raise ValueError("Image SHA-256 does not match data_base64")
        return self


class AIExistingQuestionOption(WeaveAIQuestionSchema):
    text: str | None = Field(default=None, max_length=10_000)
    image: AIImagePayload | None = None
    is_correct: bool

    @model_validator(mode="after")
    def require_content(self):
        if not self.text and self.image is None:
            raise ValueError(
                "Existing question options must contain text, an image, or both"
            )
        return self


class AIExistingQuestion(WeaveAIQuestionSchema):
    question_type: AIQuestionType
    prompt: str = Field(min_length=1, max_length=20_000)
    instruction: str | None = Field(default=None, max_length=10_000)
    image: AIImagePayload | None = None
    options: list[AIExistingQuestionOption] = Field(min_length=2, max_length=50)

    @model_validator(mode="after")
    def validate_correct_answers(self):
        correct_count = sum(1 for option in self.options if option.is_correct)
        if self.question_type == "single_choice" and correct_count != 1:
            raise ValueError(
                "A single-choice question must have exactly one correct option"
            )
        if self.question_type == "multiple_choice":
            if correct_count < 2:
                raise ValueError(
                    "A multiple-choice question must have at least two correct options"
                )
            if correct_count == len(self.options):
                raise ValueError(
                    "A multiple-choice question must have at least one incorrect option"
                )
        return self


class AIGenerateQuestionsRequest(WeaveAIQuestionSchema):
    subject: str = Field(min_length=1, max_length=200)
    academic_level: str = Field(min_length=1, max_length=200)
    generation_prompt: str = Field(min_length=1, max_length=10_000)
    question_count: int = Field(ge=1, le=50)
    question_type_counts: dict[AIQuestionType, int] | None = None
    difficulty: AIQuestionDifficulty = "medium"
    visual_mode: AIVisualMode = "auto"
    context: str | None = Field(default=None, max_length=20_000)

    @model_validator(mode="after")
    def validate_counts(self):
        if self.question_type_counts is not None:
            if any(
                type(count) is not int or count < 0
                for count in self.question_type_counts.values()
            ):
                raise ValueError(
                    "question_type_counts values must be non-negative integers"
                )
            if sum(self.question_type_counts.values()) != self.question_count:
                raise ValueError("question_type_counts must sum to question_count")
        return self


class AIRegenerateQuestionRequest(WeaveAIQuestionSchema):
    subject: str = Field(min_length=1, max_length=200)
    academic_level: str = Field(min_length=1, max_length=200)
    generation_prompt: str = Field(min_length=1, max_length=10_000)
    existing_question: AIExistingQuestion
    instruction: str = Field(min_length=1, max_length=10_000)
    difficulty: AIQuestionDifficulty = "medium"
    visual_mode: AIVisualMode = "auto"
    context: str | None = Field(default=None, max_length=20_000)


class AIResolvedImageResponse(WeaveAIQuestionSchema):
    content_type: str = Field(min_length=1, max_length=100)
    data_base64: str = Field(min_length=1, max_length=MAX_IMAGE_BASE64_LENGTH)
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    alt_text: str | None = Field(default=None, max_length=2_000)
    source: Literal["search", "generated"]
    source_url: str | None = None
    creator: str | None = None
    attribution_text: str | None = None
    license_name: str | None = None
    license_url: str | None = None


class AIQuestionOptionResponse(WeaveAIQuestionSchema):
    text: str | None = None
    is_correct: bool
    image: AIResolvedImageResponse | None = None


class AIQuestionResponse(WeaveAIQuestionSchema):
    question_type: AIQuestionType
    prompt: str
    instruction: str | None = None
    image: AIResolvedImageResponse | None = None
    options: list[AIQuestionOptionResponse]


class AICreditChargeResponse(WeaveAIQuestionSchema):
    reservation_id: UUID
    credits_charged: int = Field(ge=0)
    credits_released: int = Field(ge=0)


class AIGenerateQuestionsResponse(WeaveAIQuestionSchema):
    questions: list[AIQuestionResponse]
    repaired: bool
    charge: AICreditChargeResponse


class AIRegenerateQuestionResponse(WeaveAIQuestionSchema):
    question: AIQuestionResponse
    repaired: bool
    charge: AICreditChargeResponse
