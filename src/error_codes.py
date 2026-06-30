"""错误码定义与自定义异常。"""
from enum import Enum


class ErrorCode(str, Enum):
    """MCP 工具标准错误码。"""
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    CORRUPTED_DOCX = "CORRUPTED_DOCX"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    STYLE_CONFIG_INVALID = "STYLE_CONFIG_INVALID"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class LayoutError(Exception):
    """排版系统自定义异常，携带 errorCode 供 MCP 层转换。"""

    def __init__(self, error_code: ErrorCode, message: str) -> None:
        self.error_code = error_code
        self.message = message
        super().__init__(f"[{error_code.value}] {message}")
