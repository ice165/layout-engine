"""MCP export_document_to_format 工具集成测试。

测试 export_document_to_format 工具的核心场景：
1. docx 导出 → 成功导出，文件存在
2. pdf 请求 → UNSUPPORTED_FORMAT 错误（Phase 2/3 预留）
3. latex 请求 → UNSUPPORTED_FORMAT 错误
4. html 请求 → UNSUPPORTED_FORMAT 错误
5. 无效 task_id → TASK_NOT_FOUND 错误
"""
from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import (
    convert_document_to_docx,
    export_document_to_format,
)


def _create_docx(path: Path, doc: Document) -> str:
    """辅助：保存 docx 到 tmp_path 并创建任务。"""
    doc.save(str(path))
    result = convert_document_to_docx(str(path))
    assert result["success"] is True, f"Convert failed: {result}"
    return result["taskId"]


class TestMcpExport:
    """export_document_to_format 工具集成测试。"""

    def test_export_docx_success(self, tmp_path: Path):
        """docx 导出应成功并生成文件。"""
        doc = Document()
        doc.add_paragraph("导出测试段落。")

        task_id = _create_docx(tmp_path / "export.docx", doc)
        output_path = str(tmp_path / "exported.docx")
        result = export_document_to_format(task_id, "docx", output_path)

        assert result["success"] is True, f"Export failed: {result}"
        assert result["taskId"] == task_id
        assert result["format"] == "docx"
        assert result["outputPath"] == output_path
        assert Path(output_path).exists()
        assert Path(output_path).stat().st_size > 0

    def test_export_pdf_rejected(self, tmp_path: Path):
        """PDF 导出应在 MVP 中被拒绝，返回 UNSUPPORTED_FORMAT。"""
        doc = Document()
        doc.add_paragraph("test")
        task_id = _create_docx(tmp_path / "pdf.docx", doc)

        result = export_document_to_format(task_id, "pdf")
        assert result["success"] is False
        assert result["errorCode"] == "UNSUPPORTED_FORMAT"
        assert "Phase 2" in result["message"] or "Phase 3" in result["message"]

    def test_export_latex_rejected(self, tmp_path: Path):
        """LaTeX 导出应在 MVP 中被拒绝。"""
        doc = Document()
        doc.add_paragraph("test")
        task_id = _create_docx(tmp_path / "latex.docx", doc)

        result = export_document_to_format(task_id, "latex")
        assert result["success"] is False
        assert result["errorCode"] == "UNSUPPORTED_FORMAT"

    def test_export_html_rejected(self, tmp_path: Path):
        """HTML 导出应在 MVP 中被拒绝。"""
        doc = Document()
        doc.add_paragraph("test")
        task_id = _create_docx(tmp_path / "html.docx", doc)

        result = export_document_to_format(task_id, "html")
        assert result["success"] is False
        assert result["errorCode"] == "UNSUPPORTED_FORMAT"

    def test_export_unknown_format(self, tmp_path: Path):
        """未知格式应返回 UNSUPPORTED_FORMAT。"""
        doc = Document()
        doc.add_paragraph("test")
        task_id = _create_docx(tmp_path / "unknown.docx", doc)

        result = export_document_to_format(task_id, "xyz")
        assert result["success"] is False
        assert result["errorCode"] == "UNSUPPORTED_FORMAT"

    def test_task_not_found(self):
        """不存在的 task_id 应返回 TASK_NOT_FOUND 错误。"""
        result = export_document_to_format("bad-task-id", "docx")
        assert result["success"] is False
        assert result["errorCode"] == "TASK_NOT_FOUND"
