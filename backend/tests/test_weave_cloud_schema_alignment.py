from __future__ import annotations

import base64
import hashlib

import pytest
from pydantic import ValidationError

from app.integrations.weave.ai_authoring_schemas import (
    AIExistingQuestion,
    AIImagePayload,
)
from app.integrations.weave.auth_schemas import WeaveStaffLoginRequest


def test_cloud_login_minimum_password_length():
    with pytest.raises(ValidationError):
        WeaveStaffLoginRequest(email="teacher@example.com", password="short")
    WeaveStaffLoginRequest(email="teacher@example.com", password="longpass")


def test_cloud_image_transport_validates_checksum_and_type():
    raw = b"image-data"
    data = {
        "content_type": "image/png",
        "data_base64": base64.b64encode(raw).decode("ascii"),
        "sha256": hashlib.sha256(raw).hexdigest(),
    }
    assert AIImagePayload.model_validate(data).sha256 == data["sha256"]
    with pytest.raises(ValidationError, match="SHA-256"):
        AIImagePayload.model_validate({**data, "sha256": "0" * 64})
    with pytest.raises(ValidationError, match="Unsupported image"):
        AIImagePayload.model_validate({**data, "content_type": "image/gif"})


def test_cloud_regeneration_requires_valid_correct_option_count():
    options = [
        {"text": "A", "is_correct": True},
        {"text": "B", "is_correct": False},
    ]
    data = {
        "question_type": "single_choice",
        "prompt": "Question?",
        "options": options,
    }
    AIExistingQuestion.model_validate(data)
    with pytest.raises(ValidationError, match="exactly one"):
        AIExistingQuestion.model_validate(
            {**data, "options": [options[0], {**options[1], "is_correct": True}]}
        )
