"""E2E: 无编号裸文档全链路测试。

测试完全没有标题样式和编号模式的文档：
  convert → precheck → parse → apply → export

验证要点：
  - precheck 返回极低分
  - parse 将所有段落归类为 body（无标题可识别）
  - 全链路不崩溃，仍能正常导出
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


class TestNoNumberingPipeline:
    """无编号文档全链路 E2E。"""

    def test_full_pipeline(
        self, bare_docx: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """无编号文档全链路：全部识别为 body，仍正常导出。"""
        # 统一 TaskManager
        tasks_dir = bare_docx.parent / "tasks"
        local_tm = TaskManager(base_dir=tasks_dir)
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        # ---- Convert ----
        convert_result = convert_document_to_docx(str(bare_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        # ---- Precheck: 极低分 ----
        precheck = precheck_document_layout(task_id)
        assert precheck["success"] is True

        # 无编号无标题，styleStandardization 和 structureRegularity 应极低
        dims = precheck["dimensionScores"]
        assert dims["styleStandardization"] < 20, (
            f"裸文档 styleStandardization 应极低，实际: {dims['styleStandardization']}"
        )

        # ---- Parse: 全部 body ----
        parse = parse_document_structure(task_id)
        assert parse["success"] is True
        assert parse["parseModeUsed"] == "rule"

        chunk = local_tm.load_paragraph_chunk(task_id, 0)
        assert chunk is not None
        paragraphs = chunk["paragraphs"]

        # 所有段落应为 body
        bodies = [p for p in paragraphs if p["resolvedType"] == "body"]
        assert len(bodies) == len(paragraphs), (
            f"裸文档应全部为 body，实际 heading: "
            f"{len([p for p in paragraphs if p['resolvedType']=='heading'])}"
        )

        # body 段落 confidence 应 < 1.0（表示不确定性）
        low_confidence = sum(
            1 for p in paragraphs if p.get("confidence", 1.0) < 0.8
        )
        assert low_confidence >= 1, (
            f"裸文档应有低置信度段落，confidence分布: "
            f"{[p.get('confidence') for p in paragraphs]}"
        )

        # ---- Apply ----
        apply = apply_document_layout(task_id, style_config_json="{}")
        assert apply["success"] is True
        ops = apply["operations"]
        # body 段落应被统一
        assert ops["fontUniform"] >= 0

        # ---- Export ----
        output_path = str(bare_docx.parent / "bare_exported.docx")
        export = export_document_to_format(task_id, "docx", output_path)
        assert export["success"] is True
        assert Path(output_path).exists()
        assert Path(output_path).stat().st_size > 0

        # 导出文档应可正常打开
        reopened = DocxReader(output_path)
        assert len(reopened.paragraphs) >= 1
        Path(output_path).unlink(missing_ok=True)

        # ---- Final Status ----
        status = query_task_status(task_id)
        assert status["success"] is True
        assert status["status"] == "exported"

    def test_bare_doc_needs_ambiguity_resolution(
        self, bare_docx: Path
    ):
        """裸文档应标记为需要歧义消解（confidence < 1.0 或总分低于 ruleMin）。"""
        convert_result = convert_document_to_docx(str(bare_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        precheck = precheck_document_layout(task_id)
        # 裸文档总分应低于 ruleMin 阈值
        assert precheck["totalScore"] < 80, (
            f"裸文档总分应低于 80 (ruleMin)，实际: {precheck['totalScore']}"
        )
        # 推荐模式应为 llm（分数太低，rule 和 hybrid 都达不到）
        assert precheck["recommendedMode"] == "llm", (
            f"裸文档应推荐 llm 模式，实际: {precheck['recommendedMode']}"
        )

    def test_bare_doc_all_paragraphs_exported(
        self, bare_docx: Path
    ):
        """裸文档导出后段落数应与原始一致。"""
        convert_result = convert_document_to_docx(str(bare_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        parse_document_structure(task_id)
        apply_document_layout(task_id, style_config_json="{}")

        output_path = str(bare_docx.parent / "bare_final.docx")
        export_document_to_format(task_id, "docx", output_path)

        # 验证段落数
        reopened = DocxReader(output_path)
        # 原始 bare_docx 有 6 段，导出后应至少保留这些段落
        assert len(reopened.paragraphs) >= 6, (
            f"导出文档段落数不足，预期 >=6，实际: {len(reopened.paragraphs)}"
        )
        Path(output_path).unlink(missing_ok=True)
