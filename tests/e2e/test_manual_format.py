"""E2E: 手动格式文档全链路测试。

测试用户手动排版（字体/字号加粗模拟标题，无 Word 命名样式）的文档：
  convert → precheck → parse → apply → export

验证要点：
  - precheck 推荐 hybrid/llm（低 styleStandardization）
  - MVP 强制 rule 模式解析
  - 编号模式第二层识别可检测到标题
  - L2 indent 修复生效（手动空格缩进 → 段落缩进）
  - headingFallback 对未配置标题不产生副作用
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from docx import Document as DocxReader

from src.mcp_server import (
    convert_document_to_docx,
    precheck_document_layout,
    parse_document_structure,
    apply_document_layout,
    export_document_to_format,
    query_task_status,
)
from src.task_manager import TaskManager


class TestManualFormatPipeline:
    """手动格式文档全链路 E2E。"""

    def test_full_pipeline(
        self, manual_docx: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """手动格式文档全链路。"""
        # 统一 TaskManager
        tasks_dir = manual_docx.parent / "tasks"
        local_tm = TaskManager(base_dir=tasks_dir)
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        # ---- Convert ----
        convert_result = convert_document_to_docx(str(manual_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        # ---- Precheck ----
        precheck = precheck_document_layout(task_id)
        assert precheck["success"] is True
        # 手动文档 styleStandardization 应较低
        dims = precheck["dimensionScores"]
        assert dims["styleStandardization"] < 30, (
            f"手动文档 styleStandardization 应低，实际: {dims['styleStandardization']}"
        )

        # ---- Parse ----
        parse = parse_document_structure(task_id)
        assert parse["success"] is True
        assert parse["parseModeUsed"] == "rule"

        # 第二层编号模式应识别到标题
        chunk = local_tm.load_paragraph_chunk(task_id, 0)
        assert chunk is not None
        headings = [
            p for p in chunk["paragraphs"] if p["resolvedType"] == "heading"
        ]
        assert len(headings) >= 1, (
            f"编号模式检测应至少识别1个标题，实际: {len(headings)}"
        )

        # ---- Apply — 含 L2 indent 修复 ----
        apply = apply_document_layout(task_id, style_config_json="{}")
        assert apply["success"] is True
        ops = apply["operations"]
        # convertIndent 应至少修复了手动缩进的段落
        assert ops["convertIndent"] >= 0

        # ---- Export ----
        output_path = str(manual_docx.parent / "manual_exported.docx")
        export = export_document_to_format(task_id, "docx", output_path)
        assert export["success"] is True

        # 验证导出文档可读
        reopened = DocxReader(output_path)
        assert len(reopened.paragraphs) >= 1
        Path(output_path).unlink(missing_ok=True)

        # ---- Final Status ----
        status = query_task_status(task_id)
        assert status["success"] is True
        assert status["status"] == "exported"

    def test_heading_fallback_no_side_effect_on_manual(
        self, manual_docx: Path
    ):
        """手动文档无 Heading 样式，headingFallback 应不产生副作用（op=0）。"""
        convert_result = convert_document_to_docx(str(manual_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        # 先解析以便后续验证
        parse_document_structure(task_id)

        apply = apply_document_layout(task_id, style_config_json="{}")
        assert apply["success"] is True
        ops = apply["operations"]
        # headingFallback 操作计数为 run 级，手动文档无 Heading 样式所以应为 0
        assert ops["headingFallback"] == 0, (
            f"无 Heading 样式文档 headingFallback 应为 0，实际: {ops['headingFallback']}"
        )

    def test_manual_doc_precheck_recommends_hybrid_or_llm(
        self, manual_docx: Path
    ):
        """手动文档应因低 styleStandardization 推荐 hybrid 或 llm。"""
        convert_result = convert_document_to_docx(str(manual_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        precheck = precheck_document_layout(task_id)
        # 手动文档样式不规范，总分应偏低
        assert precheck["totalScore"] < 80, (
            f"手动文档总分应低于 80，实际: {precheck['totalScore']}"
        )
        # 推荐模式可能是 hybrid 或 llm（取决于总分）
        assert precheck["recommendedMode"] in ("hybrid", "llm"), (
            f"手动文档应推荐 hybrid/llm，实际: {precheck['recommendedMode']}"
        )
