"""输入契约（阶段 2 最小集）：联系人必须绑定证据、角色受限。"""
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from signallens.enums import ContactScope, VerificationLevel


class ContactPointCreate(BaseModel):
    kind: str = Field(pattern="^(email|phone)$")
    value: str = Field(min_length=3, max_length=320)
    normalized: str | None = None
    scope: ContactScope = ContactScope.contact
    source_url: str = Field(min_length=1)
    fetched_at: datetime
    evidence_id: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_evidence_binding(self):
        if self.evidence_id <= 0:
            raise ValueError("ContactPoint 必须绑定有效 evidence_id")
        if self.kind == "email" and "@" not in self.value:
            raise ValueError("email 类型的 ContactPoint 必须包含 @")
        return self


class ContactCreate(BaseModel):
    company_id: int = Field(gt=0)
    name: str = Field(min_length=1, max_length=200)
    title: str | None = None
    role_match: str | None = None
    source_url: str = Field(min_length=1)
    fetched_at: datetime
    verification: VerificationLevel = VerificationLevel.unverified
    evidence_id: int = Field(gt=0)
    points: list[ContactPointCreate] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_evidence_binding(self):
        if self.evidence_id <= 0:
            raise ValueError("Contact 必须绑定有效 evidence_id")
        return self
