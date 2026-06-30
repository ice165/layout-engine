"""MCP convert_document_to_docx 工具集成测试。

测试 convert_document_to_docx 工具的三个核心场景：
1. 正常 docx 文件 → 返回 taskId
2. 不存在的文件 → 返回 FILE_NOT_FOUND 错误
3. 非 docx 文件 → 返回 UNSUPPORTED_FORMAT 错误
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import convert_document_to_docx  # noqa: E402


class TestMcpConvert:
    """convert_document_to_docx 工具集成测试。"""

    def test_success(self):
        """正常 docx 文件应返回 success=True 和有效 taskId（UUID 36 字符）。"""
        with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
            doc = Document()
            doc.add_paragraph("测试段落")
            doc.save(f.name)

        try:
            result = convert_document_to_docx(f.name)
            assert result["success"] is True
            assert "taskId" in result
            assert len(result["taskId"]) == 36
            assert result["format"] == "docx"
            assert result["sourcePath"] == f.name
        finally:
            Path(f.name).unlink(missing_ok=True)

    def test_file_not_found(self):
        """不存在的文件应返回 success=False，errorCode=FILE_NOT_FOUND。"""
        result = convert_document_to_docx("/nonexistent/path/to/file.docx")
        assert result["success"] is False
        assert result["errorCode"] == "FILE_NOT_FOUND"
        assert "文件不存在" in result["message"]

    def test_unsupported_format(self):
        """非 .docx 后缀文件应返回 UNSUPPORTED_FORMAT 错误。"""
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"plain text content")

        try:
            result = convert_document_to_docx(f.name)
            assert result["success"] is False
            assert result["errorCode"] == "UNSUPPORTED_FORMAT"
            assert "docx" in result["message"]
        finally:
            Path(f.name).unlink(missing_ok=True)
