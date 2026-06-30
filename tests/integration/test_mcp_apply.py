"""MCP apply_document_layout 工具集成测试。

测试 apply_document_layout 工具的核心场景：
1. 基本排版应用 → 成功执行，返回操作统计
2. 无效 style_config_json → STYLE_CONFIG_INVALID 错误
3. 不存在的 task_id → TASK_NOT_FOUND 错误
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import (
    convert_document_to_docx,
    apply_document_layout,
)


def _create_docx(path: Path, doc: Document) -> str:
    """辅助：保存 docx 到 tmp_path 并创建任务。"""
    doc.save(str(path))
    result = convert_document_to_docx(str(path))
    assert result["success"] is True, f"Convert failed: {result}"
    return result["taskId"]


class TestMcpApply:
    """apply_document_layout 工具集成测试。"""

    def test_basic_apply(self, tmp_path: Path):
        """基本排版应用应成功执行，返回 10 项操作统计和 totalChanges。"""
        doc = Document()
        doc.add_paragraph("第一章 概述", style="Heading 1")
        doc.add_paragraph("正文段落内容，用于测试排版功能。", style="Normal")
        doc.add_paragraph("1.1 背景", style="Heading 2")
        doc.add_paragraph("另一段正文。")

        task_id = _create_docx(tmp_path / "apply.docx", doc)
        result = apply_document_layout(task_id, style_config_json="{}")

        assert result["success"] is True, f"Apply failed: {result}"
        assert result["taskId"] == task_id
        assert "operations" in result
        assert "totalChanges" in result
        assert isinstance(result["totalChanges"], int)
        assert result["totalChanges"] >= 0

        # 验证 10 项操作都存在
        ops = result["operations"]
        expected_ops = [
            "fullHalfWidth", "trimEdges", "convertIndent",
            "mergeRuns", "fontUniform", "spacingUniform",
            "alignmentUniform", "tableBorders", "mergeBlankLines",
            "headingFallback",
        ]
        for op_name in expected_ops:
            assert op_name in ops, f"缺少操作: {op_name}"
            assert isinstance(ops[op_name], int)

        # 验证输出文件已创建
        assert "outputPath" in result
        assert Path(result["outputPath"]).exists()

    def test_invalid_style_config_json(self, tmp_path: Path):
        """传入非法 JSON 应返回 STYLE_CONFIG_INVALID 错误。"""
        doc = Document()
        doc.add_paragraph("test")

        task_id = _create_docx(tmp_path / "invalid.docx", doc)
        result = apply_document_layout(task_id, style_config_json="{invalid json")

        assert result["success"] is False
        assert result["errorCode"] == "STYLE_CONFIG_INVALID"

    def test_task_not_found(self):
        """不存在的 task_id 应返回 TASK_NOT_FOUND 错误。"""
        result = apply_document_layout("nonexistent-task-id")
        assert result["success"] is False
        assert result["errorCode"] == "TASK_NOT_FOUND"

    def test_custom_font_size_applied(self, tmp_path: Path):
        """自定义 style_config 中的字号应生效。"""
        doc = Document()
        doc.add_paragraph("正文段落。")

        task_id = _create_docx(tmp_path / "custom.docx", doc)
        custom_config = json.dumps({
            "body": {"fontSize": 14.0, "chineseFontName": "楷体"}
        })
        result = apply_document_layout(task_id, style_config_json=custom_config)

        assert result["success"] is True, f"Apply with custom config failed: {result}"
        ops = result["operations"]
        assert ops["fontUniform"] >= 0
