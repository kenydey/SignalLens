"""领域枚举（存字符串，便于 SQLite 与审计）。"""
from enum import Enum


class RunMode(str, Enum):
    live = "live"
    fixture = "fixture"


class RunKind(str, Enum):
    discovery = "discovery"
    enrichment = "enrichment"


class RunStatus(str, Enum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"


class SignalType(str, Enum):
    expansion = "expansion"
    hiring = "hiring"
    funding = "funding"
    product_launch = "product_launch"
    leadership = "leadership"
    customer = "customer"
    partnership = "partnership"
    procurement = "procurement"
    contract_award = "contract_award"
    technology = "technology"
    regulatory = "regulatory"
    other = "other"


class VerificationLevel(str, Enum):
    official = "official"
    reputable = "reputable"
    unverified = "unverified"


class BuyingStage(str, Enum):
    trigger = "trigger"
    research = "research"
    decision = "decision"
    unknown = "unknown"


class SuppressionType(str, Enum):
    domain = "domain"
    email = "email"
    phone = "phone"


class ContactScope(str, Enum):
    company_main = "company_main"
    department = "department"
    contact = "contact"


class ProviderStatus(str, Enum):
    ok = "ok"
    warning = "warning"
    degraded = "degraded"
    disabled = "disabled"
    error = "error"
