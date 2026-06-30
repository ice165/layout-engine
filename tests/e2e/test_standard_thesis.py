"""E2E: 标准论文全链路测试。

测试标准 Named Style 文档的完整流水线：
  convert → precheck → parse → apply → export → query_status

验证要点：
  - 全链路无错误（所有步骤 success=True）
  - precheck 评分正常（Named Style 应得高分）
  - parse 正确识别 Heading 1/2
  - apply 执行 headingFallback
  - export 生成有效 docx
  - 最终 status = "exported"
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


class TestStandardThesisPipeline:
    """标准论文文档全链路 E2E。"""

    def test_full_pipeline(
        self, thesis_docx: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """标准论文全链路：convert→precheck→parse→apply→export→report。"""
        # 使用统一 TaskManager（指向 tmp 目录）
        tasks_dir = thesis_docx.parent / "tasks"
        local_tm = TaskManager(base_dir=tasks_dir)
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        # ---- Step 1: Convert ----
        convert_result = convert_document_to_docx(str(thesis_docx))
        assert convert_result["success"] is True, f"Convert failed: {convert_result}"
        task_id = convert_result["taskId"]
        assert len(task_id) == 36
        assert convert_result["format"] == "docx"

        # ---- Step 2: Precheck ----
        precheck_result = precheck_document_layout(task_id)
        assert precheck_result["success"] is True, f"Precheck failed: {precheck_result}"
        assert precheck_result["taskId"] == task_id
        assert precheck_result["totalScore"] >= 50, (
            f"标准论文应有合理分数，实际: {precheck_result['totalScore']}"
        )
        # Named Style 文档推荐 rule 或 hybrid（取决于段落数和样式比例）
        assert precheck_result["recommendedMode"] in ("rule", "hybrid"), (
            f"应推荐 rule/hybrid 模式，实际: {precheck_result['recommendedMode']}"
        )
        # 标准论文无歧义风险
        risks = precheck_result.get("riskList", [])
        ambiguous_risks = [
            r for r in risks
            if "ambiguous" in str(r.get("description", "")).lower()
            or "无法识别" in str(r.get("description", ""))
        ]
        assert len(ambiguous_risks) == 0, f"标准论文不应有歧义风险: {ambiguous_risks}"

        # ---- Step 3: Parse ----
        parse_result = parse_document_structure(task_id)
        assert parse_result["success"] is True, f"Parse failed: {parse_result}"
        assert parse_result["parseModeUsed"] == "rule"
        assert parse_result["totalParagraphs"] >= 6

        # 验证段落分片 v3.1 数据
        chunk = local_tm.load_paragraph_chunk(task_id, 0)
        assert chunk is not None, "应生成段落分片"
        assert chunk["version"] == "1.0"
        paragraphs = chunk["paragraphs"]

        # 至少应识别出 heading
        headings = [p for p in paragraphs if p["resolvedType"] == "heading"]
        assert len(headings) >= 3, f"应至少识别3个标题，实际: {len(headings)}"

        # 验证 v3.1 字段
        for p in paragraphs:
            assert "runs" in p
            assert "formatFeatures" in p
            assert "resolvedByLLM" in p
            assert p["resolvedByLLM"] is False, "MVP 不应有 LLM 解析"

        # ---- Step 4: Apply ----
        style_json = json.dumps({
            "body": {"chineseFontName": "宋体", "fontSize": 12.0},
            "heading1": {"chineseFontName": "黑体", "fontSize": 16.0, "bold": True},
            "heading2": {"chineseFontName": "黑体", "fontSize": 14.0, "bold": True},
            "headingFallback": {"strategy": "inherit_parent"},
        })
        apply_result = apply_document_layout(task_id, styleConfig=json.loads(style_json))
        assert apply_result["success"] is True, f"Apply failed: {apply_result}"
        assert apply_result["totalChanges"] >= 0
        ops = apply_result["operations"]
        assert "headingFallback" in ops

        # ---- Step 5: Export ----
        output_path = str(thesis_docx.parent / "thesis_exported.docx")
        export_result = export_document_to_format(task_id, "docx", output_path)
        assert export_result["success"] is True, f"Export failed: {export_result}"
        assert export_result["format"] == "docx"
        assert Path(output_path).exists()
        assert Path(output_path).stat().st_size > 0

        # 验证导出的 docx 可被 python-docx 正常打开
        reopened = DocxReader(output_path)
        assert len(reopened.paragraphs) >= 1, "导出的文档应有段落"

        # 清理导出文件
        Path(output_path).unlink(missing_ok=True)

        # ---- Step 6: Query Status ----
        status_result = query_task_status(task_id)
        assert status_result["success"] is True
        assert status_result["status"] == "exported"

    def test_precheck_dimensions_are_valid(
        self, thesis_docx: Path
    ):
        """验证四维评分都在合理范围内。"""
        convert_result = convert_document_to_docx(str(thesis_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        precheck = precheck_document_layout(task_id)
        dims = precheck["dimensionScores"]

        assert 0 <= dims["styleStandardization"] <= 40
        assert 0 <= dims["structureRegularity"] <= 25
        assert 0 <= dims["formatConsistency"] <= 20
        assert 0 <= dims["elementCompatibility"] <= 15
        # 总和等于 totalScore
        assert sum(dims.values()) == precheck["totalScore"]

    def test_no_large_paragraph_triggers_sharding(
        self, thesis_docx: Path
    ):
        """标准论文段落数少，shardCount 应为 1。"""
        convert_result = convert_document_to_docx(str(thesis_docx))
        assert convert_result["success"] is True
        task_id = convert_result["taskId"]

        parse_result = parse_document_structure(task_id)
        assert parse_result["shardCount"] == 1, (
            f"标准论文应仅1个分片，实际: {parse_result['shardCount']}"
        )
