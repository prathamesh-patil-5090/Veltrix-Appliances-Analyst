from enum import StrEnum


class UserRole(StrEnum):
    STAFF = "staff"
    LEADERSHIP = "leadership"


class SenderRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class ExportFormat(StrEnum):
    XLSX = "xlsx"
    PDF = "pdf"


class DocAccessLevel(StrEnum):
    STAFF = "staff"
    LEADERSHIP = "leadership"


class DocStatus(StrEnum):
    FINAL = "final"
    DRAFT = "draft"
    SUPERSEDED = "superseded"
