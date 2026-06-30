"""MCP query_task_status 工具集成测试。

测试 query_task_status 工具的核心场景：
1. 有效任务 → 返回元数据、状态、产物路径
2. 不存在任务 → TASK_NOT_FOUND 错误
3. 任务状态随流水线推进而变化
"""
from __future__ import annotations

from pathlib import Path

import pytest
from docx import Document

from src.mcp_server import (
    convert_document_to_docx,
    precheck_document_layout,
    parse_document_structure,
    apply_document_layout,
    export_document_to_format,
    query_task_status,
)
from src.task_manager import TaskManager


def _create_docx(path: Path, doc: Document) -> str:
    """辅助：保存 docx 到 tmp_path 并创建任务。"""
    doc.save(str(path))
    result = convert_document_to_docx(str(path))
    assert result["success"] is True, f"Convert failed: {result}"
    return result["taskId"]


class TestMcpQueryStatus:
    """query_task_status 工具集成测试。"""

    def test_valid_task_after_convert(self, tmp_path: Path):
        """创建任务后立即查询，状态应为 converted，含基本元数据。"""
        doc = Document()
        doc.add_paragraph("查询测试段落。", style="Normal")

        task_id = _create_docx(tmp_path / "query.docx", doc)
        result = query_task_status(task_id)

        assert result["success"] is True
        assert result["taskId"] == task_id
        assert result["status"] == "converted"
        assert "sourcePath" in result
        assert "createdAt" in result
        assert "updatedAt" in result
        assert "expiresAt" in result
        assert "metadata" in result
        assert "artifacts" in result

    def test_invalid_task(self):
        """不存在的 task_id 应返回 TASK_NOT_FOUND 错误。"""
        result = query_task_status("00000000-0000-0000-0000-000000000000")
        assert result["success"] is False
        assert result["errorCode"] == "TASK_NOT_FOUND"

    def test_status_progresses_through_pipeline(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """任务状态应随流水线各阶段推进而变化。"""
        # 统一 TaskManager 到 tmp_path，确保 write 和 read 使用同一实例
        local_tm = TaskManager(base_dir=tmp_path / "tasks")
        monkeypatch.setattr("src.mcp_server._task_manager", local_tm)

        doc = Document()
        doc.add_paragraph("流水线测试。", style="Normal")

        task_id = _create_docx(tmp_path / "pipeline.docx", doc)

        # 阶段 1: converted
        r = query_task_status(task_id)
        assert r["status"] == "converted"

        # 阶段 2: prechecked
        precheck_document_layout(task_id)
        r = query_task_status(task_id)
        assert r["status"] == "prechecked"
        assert r["artifacts"]["precheckResult"] is not None

        # 阶段 3: structure_parsed
        parse_document_structure(task_id)
        r = query_task_status(task_id)
        assert r["status"] == "structure_parsed"
        assert r["artifacts"]["structureShards"] is not None

        # 阶段 4: layout_applied
        apply_document_layout(task_id, style_config_json="{}")
        r = query_task_status(task_id)
        assert r["status"] == "layout_applied"
        assert r["artifacts"]["layoutOutput"] is not None

        # 阶段 5: exported — 不使用自定义路径，让 export 保存到默认位置
        export_document_to_format(task_id, "docx")
        r = query_task_status(task_id)
        assert r["status"] == "exported"
        assert r["artifacts"]["exportedOutput"] is not None
