"""API 요청/응답 스키마."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator

VALUE_MAX = 256
EXCERPT_MAX = 16_384


class DecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    reviewer_alias: str = Field(min_length=1, max_length=40)
    reason: str = Field(min_length=1, max_length=500)
    expected_revision: int | None = Field(default=None, ge=0)

    @field_validator("reviewer_alias", "reason")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("공백만으로는 입력할 수 없습니다.")
        return value


class CorrectionRequest(BaseModel):
    path: str = Field(min_length=1, max_length=64)
    value: str | int
    excerpt: str | None = Field(default=None, max_length=EXCERPT_MAX)
    char_start: int | None = Field(default=None, ge=0)
    char_end: int | None = Field(default=None, ge=0)
    row_anchor: str | None = Field(default=None, min_length=1, max_length=EXCERPT_MAX)
    reviewer_alias: str = Field(min_length=1, max_length=40)
    reason: str = Field(min_length=1, max_length=500)
    expected_revision: int | None = Field(default=None, ge=0)

    @field_validator("reviewer_alias", "reason")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("공백만으로는 입력할 수 없습니다.")
        return value

    @field_validator("value")
    @classmethod
    def value_bounded(cls, value: str | int) -> str | int:
        if isinstance(value, str) and len(value) > VALUE_MAX:
            raise ValueError(f"수정값은 {VALUE_MAX}자 이하여야 합니다.")
        return value


class RevalidateRequest(BaseModel):
    expected_revision: int | None = Field(default=None, ge=0)
