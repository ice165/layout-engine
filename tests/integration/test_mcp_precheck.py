"""MCP precheck_document_layout 工具集成测试。

测试 precheck_document_layout 工具的核心场景：
1. Named Style 文档（Heading 1 + Normal）→ 高分
2. 手动格式文档（纯 Normal 样式，无编号）→ 低分
3. 不存在的 task_id → TASK_NOT_FOUND 错误
"""
from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import (
    convert_document_to_docx,
    precheck_document_layout,
)


def _create_docx(path: Path, doc: Document) -> str:
    """辅助：保存 docx 到 tmp_path 并创建任务。"""
    doc.save(str(path))
    result = convert_document_to_docx(str(path))
    assert result["success"] is True, f"Convert failed: {result}"
    return result["taskId"]


class TestMcpPrecheck:
    """precheck_document_layout 工具集成测试。"""

    def test_named_style_doc_high_score(self, tmp_path: Path):
        """Named Style 文档应返回较高分（styleStandardization > 20）和合理推荐模式。"""
        doc = Document()
        doc.add_paragraph("第一章 概述", style="Heading 1")
        doc.add_paragraph("这是一段正文内容，用于测试预检评分系统。", style="Normal")
        doc.add_paragraph("1.1 背景介绍", style="Heading 2")
        doc.add_paragraph("这是另一段正文内容。", style="Normal")
        doc.add_paragraph("1.2 研究方法", style="Heading 2")
        doc.add_paragraph("研究方法正文。", style="Normal")

        task_id = _create_docx(tmp_path / "named.docx", doc)
        result = precheck_document_layout(task_id)

        assert result["success"] is True, f"Precheck failed: {result}"
        assert result["taskId"] == task_id
        # 有 Named Style，styleStandardization 应 >= 20
        assert result["dimensionScores"]["styleStandardization"] >= 20
        assert result["recommendedMode"] in ("rule", "hybrid")
        assert "dimensionScores" in result
        assert "riskList" in result
        assert "basicStats" in result
        # v3.1 字段
        assert "mathFormulaCount" in result["basicStats"]
        assert "estimatedLatexFidelity" in result["basicStats"]

    def test_manual_doc_low_score(self, tmp_path: Path):
        """纯手动格式文档（无命名样式，无编号）应返回低分。"""
        doc = Document()
        for i in range(5):
            doc.add_paragraph(f"这是第{i+1}段正文内容，没有使用任何标题样式。")

        task_id = _create_docx(tmp_path / "manual.docx", doc)
        result = precheck_document_layout(task_id)

        assert result["success"] is True, f"Precheck failed: {result}"
        assert result["taskId"] == task_id
        # 无标题样式，styleStandardization 维度应低
        assert result["dimensionScores"]["styleStandardization"] < 30

    def test_task_not_found(self):
        """不存在的 task_id 应返回 TASK_NOT_FOUND 错误。"""
        result = precheck_document_layout("00000000-0000-0000-0000-000000000000")
        assert result["success"] is False
        assert result["errorCode"] == "TASK_NOT_FOUND"
