from enum import StrEnum

from pydantic import BaseModel


class ErrorCode(StrEnum):
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"

    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"


class Error(BaseModel):
    error_code: ErrorCode
    user_feedback: str
