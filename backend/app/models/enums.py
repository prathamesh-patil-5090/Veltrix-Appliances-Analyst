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
