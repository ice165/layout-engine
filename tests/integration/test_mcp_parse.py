"""MCP parse_document_structure 工具集成测试。

测试 parse_document_structure 工具的核心场景：
1. 结构化文档（Heading 1/2 + 正文）→ 正确解析，生成分片
2. 强制 rule 模式（hybrid 参数被忽略，返回 parseModeUsed="rule"）
3. 分片创建验证（paragraphs.json 存在且含 v3.1 字段）

注意：parse_document_structure 使用 src.mcp_server 的全局 _task_manager，
测试通过 monkeypatch 将其替换为指向 tmp_path 的实例。
"""
from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import (
    convert_document_to_docx,
    parse_document_structure,
)
from src.task_manager import TaskManager


def _create_docx(path: Path, doc: Document) -> str:
    """辅助：保存 docx 到 tmp_path 并创建任务。"""
    doc.save(str(path))
    result = convert_document_to_docx(str(path))
    assert result["success"] is True, f"Convert failed: {result}"
    return result["taskId"]


class TestMcpParse:
    """parse_document_structure 工具集成测试。"""

    def test_structured_doc_parses_headings(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """结构化文档应正确识别标题和正文，并生成分片。"""
        # 将全局 TaskManager 替换为指向 tmp_path 的实例
        local_tm = TaskManager(base_dir=tmp_path / "tasks")
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        doc = Document()
        doc.add_paragraph("第一章 引言", style="Heading 1")
        doc.add_paragraph("这是一段引言正文。", style="Normal")
        doc.add_paragraph("1.1 研究背景", style="Heading 2")
        doc.add_paragraph("背景描述段落。", style="Normal")
        doc.add_paragraph("1.2 研究目的", style="Heading 2")
        doc.add_paragraph("目的描述段落。", style="Normal")

        task_id = _create_docx(tmp_path / "structured.docx", doc)
        result = parse_document_structure(task_id)

        assert result["success"] is True, f"Parse failed: {result}"
        assert result["taskId"] == task_id
        assert result["parseModeUsed"] == "rule"
        assert result["totalParagraphs"] == 6
        assert result["shardCount"] >= 1

        # 验证分片已保存（使用同一个 TaskManager 实例）
        chunk = local_tm.load_paragraph_chunk(task_id, 0)
        assert chunk is not None
        assert chunk["version"] == "1.0"
        assert chunk["shardIndex"] == 0
        assert chunk["shardTotal"] >= 1
        assert "paragraphs" in chunk

        # 每个段落含 v3.1 字段
        for p in chunk["paragraphs"]:
            assert "runs" in p
            assert "formatFeatures" in p
            assert "resolvedByLLM" in p
            assert "llmReasoning" in p

    def test_force_rule_mode(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """传入 parse_mode="hybrid" 应强制返回 parseModeUsed="rule"。"""
        local_tm = TaskManager(base_dir=tmp_path / "tasks")
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        doc = Document()
        doc.add_paragraph("测试段落")

        task_id = _create_docx(tmp_path / "test.docx", doc)
        result = parse_document_structure(task_id, parse_mode="hybrid")

        assert result["success"] is True, f"Parse failed: {result}"
        assert result["parseModeUsed"] == "rule"

    def test_chunk_creation(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """分片应包含正确的段落数据。"""
        local_tm = TaskManager(base_dir=tmp_path / "tasks")
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        doc = Document()
        doc.add_paragraph("第一章 概述", style="Heading 1")
        doc.add_paragraph("正文内容。")

        task_id = _create_docx(tmp_path / "chunk.docx", doc)
        parse_document_structure(task_id)

        chunk = local_tm.load_paragraph_chunk(task_id, 0)
        assert chunk is not None
        assert len(chunk["paragraphs"]) == 2

        # 验证标题识别
        heading = chunk["paragraphs"][0]
        assert heading["resolvedType"] == "heading"
        assert heading["resolvedLevel"] == 1
        assert heading["confidence"] == 1.0

        # 验证正文字段
        body = chunk["paragraphs"][1]
        assert body["resolvedType"] == "body"
        assert body["resolvedLevel"] == 0
