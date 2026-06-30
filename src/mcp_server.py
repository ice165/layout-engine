"""FastMCP 入口 — 6 个 MCP 工具。

提供文档排版系统的 MCP 工具集，通过 stdio 传输与 MCP 客户端通信。

工具列表：
  1. convert_document_to_docx  — 格式转换 + 懒任务创建（MVP: docx 仅支持）
  2. precheck_document_layout  — 预检评分 + 风险检测
  3. parse_document_structure  — 结构解析（强制 rule 模式）
  4. apply_document_layout     — L1+L2 排版 + headingFallback
  5. export_document_to_format — docx 导出（pdf/latex/html → Phase 2/3 错误）
  6. query_task_status         — 任务状态 + 产物路径查询

所有工具统一返回 {"success": True/False, ...} 格式。
错误响应：{"success": False, "errorCode": "...", "message": "..."}
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from mcp.server import FastMCP

from src.error_codes import ErrorCode, LayoutError
from src.task_manager import TaskManager
from src.converters.docx_reader import read_docx, save_docx
from src.analyzer.precheck import run_precheck
from src.analyzer.structure_parser import parse_structure
from src.layout.style_applier import apply_layout
from src.exporter.format_exporter import export_to_docx
from src.report.report_generator import generate_report

# ---------------------------------------------------------------------------
# FastMCP 实例
# ---------------------------------------------------------------------------
mcp = FastMCP("Layout MCP Server")

# ---------------------------------------------------------------------------
# 全局 TaskManager（可通过环境变量配置工作目录）
# ---------------------------------------------------------------------------
_default_tasks_dir = os.environ.get("LAYOUT_TASKS_DIR", "/tmp/layout_tasks")
_task_manager = TaskManager(base_dir=Path(_default_tasks_dir))

# ---------------------------------------------------------------------------
# 默认样式配置
# ---------------------------------------------------------------------------
DEFAULT_STYLE = {
    "body": {
        "chineseFontName": "宋体",
        "westernFontName": "Times New Roman",
        "fontSize": 12.0,
        "lineSpacing": 1.5,
        "alignment": "justify",
    },
    "heading1": {"chineseFontName": "黑体", "fontSize": 16.0, "bold": True},
    "heading2": {"chineseFontName": "黑体", "fontSize": 14.0, "bold": True},
    "heading3": {"chineseFontName": "黑体", "fontSize": 13.0, "bold": True},
    "headingFallback": {"strategy": "inherit_parent"},
}


# ============================================================================
# 响应辅助函数
# ============================================================================
def _success_response(data: dict | None = None) -> dict:
    """构建成功响应。"""
    result: dict = {"success": True}
    if data:
        result.update(data)
    return result


def _error_response(error_code: str, message: str) -> dict:
    """构建错误响应。"""
    return {"success": False, "errorCode": error_code, "message": message}


# ============================================================================
# 验证辅助函数
# ============================================================================
def _get_task_doc(task_id: str) -> tuple:
    """根据 task_id 获取任务信息并打开对应 docx。

    Returns:
        (doc, meta_dict) — Document 对象与任务元数据。

    Raises:
        LayoutError: 任务不存在、源文件不存在或格式错误时。
    """
    if not _task_manager.task_exists(task_id):
        raise LayoutError(ErrorCode.TASK_NOT_FOUND, f"任务 {task_id} 不存在")

    meta = _task_manager.get_meta(task_id)
    inputPath = meta.get("sourcePath", "")

    if not inputPath or not Path(inputPath).exists():
        raise LayoutError(ErrorCode.FILE_NOT_FOUND, f"源文件不存在: {inputPath}")

    if not inputPath.lower().endswith(".docx"):
        raise LayoutError(
            ErrorCode.UNSUPPORTED_FORMAT,
            f"不支持的源文件格式: {Path(inputPath).suffix}。MVP 仅支持 .docx。",
        )

    doc = read_docx(inputPath)
    return doc, meta


# ============================================================================
# 工具 1: convert_document_to_docx
# ============================================================================
@mcp.tool()
def convert_document_to_docx(inputPath: str) -> dict:
    """格式转换 + 懒任务创建（MVP 仅支持 .docx 输入）。

    验证源文件存在且为 .docx 格式，创建排版任务并返回 taskId。

    Args:
        inputPath: 源 .docx 文件的绝对路径。
    """
    try:
        path = Path(inputPath)
        if not path.exists():
            return _error_response("FILE_NOT_FOUND", f"文件不存在: {inputPath}")
        if path.suffix.lower() not in (".docx",):
            return _error_response(
                "UNSUPPORTED_FORMAT",
                f"不支持的格式: {path.suffix}。MVP 仅支持 .docx。",
            )

        # 验证文件可读
        doc = read_docx(str(path))

        # 创建任务
        task_id = _task_manager.create_task(str(path))
        _task_manager.update_meta(
            task_id, status="converted", originalFormat=path.suffix.lower()
        )

        return _success_response({
            "taskId": task_id,
            "sourcePath": str(path),
            "format": "docx",
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 2: precheck_document_layout
# ============================================================================
@mcp.tool()
def precheck_document_layout(task_id: str) -> dict:
    """预检评分 + 风险检测。

    对已转换的任务执行四维评分（样式标准化/结构规整度/格式一致性/元素兼容性），
    返回总分、推荐模式、风险列表和基础统计信息。

    Args:
        task_id: 任务 ID（由 convert_document_to_docx 返回）。
    """
    try:
        doc, meta = _get_task_doc(task_id)

        result = run_precheck(doc)

        # 保存预检结果
        _task_manager.save_json(task_id, "precheck_result.json", result)
        _task_manager.update_meta(
            task_id,
            status="prechecked",
            precheckScore=result["totalScore"],
            recommendedMode=result["recommendedMode"],
        )

        return _success_response({
            "taskId": task_id,
            "totalScore": result["totalScore"],
            "recommendedMode": result["recommendedMode"],
            "dimensionScores": result["dimensionScores"],
            "riskList": result["riskList"],
            "basicStats": result["basicStats"],
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 3: parse_document_structure
# ============================================================================
@mcp.tool()
def parse_document_structure(task_id: str, parse_mode: str = "rule") -> dict:
    """结构解析（MVP 强制 rule 模式，不调用 LLM）。

    使用双层标题识别算法解析文档结构：
      第一层: Word 样式匹配 (Heading 1-6 / 标题 1-6)
      第二层: 编号模式正则匹配 (第一章、1.1、一、等)

    Args:
        task_id: 任务 ID。
        parse_mode: 解析模式（MVP 始终强制为 "rule"）。
    """
    try:
        doc, meta = _get_task_doc(task_id)

        result = parse_structure(doc, task_id, parse_mode, _task_manager)

        return _success_response({
            "taskId": task_id,
            "parseModeUsed": result["parseModeUsed"],
            "totalParagraphs": result["totalParagraphs"],
            "shardCount": result["shardCount"],
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 4: apply_document_layout
# ============================================================================
@mcp.tool()
def apply_document_layout(task_id: str = "", styleConfig: dict | None = None) -> dict:
    """L1+L2 排版执行 + headingFallback（v3.1）。

    按序执行 10 项操作：
      L1: 全半角转换、字体/字号/间距/对齐统一、表格边框
      L2: 空白清理、缩进转换、run 合并、空行合并
      末尾: headingFallback（未配置标题自动继承）

    Args:
        task_id: 任务 ID。
        styleConfig: 样式配置字典，会与默认配置合并。
    """
    try:
        doc, meta = _get_task_doc(task_id)

        # 解析并合并样式配置（修复 C4：深层合并 heading1-6）
        user_config = styleConfig or {}
        merged_config = {**DEFAULT_STYLE, **user_config}
        # 深层合并 body
        if "body" in user_config and "body" in DEFAULT_STYLE:
            merged_config["body"] = {**DEFAULT_STYLE["body"], **user_config["body"]}
        # 深层合并 heading1-6（修复 C4）
        for level in range(1, 7):
            key = f"heading{level}"
            if key in user_config and key in DEFAULT_STYLE:
                merged_config[key] = {**DEFAULT_STYLE[key], **user_config[key]}
        # 深层合并 headingFallback
        if "headingFallback" in user_config and "headingFallback" in DEFAULT_STYLE:
            merged_config["headingFallback"] = {
                **DEFAULT_STYLE["headingFallback"],
                **user_config["headingFallback"],
            }

        layout_result = apply_layout(doc, merged_config)

        # 保存排版后的文档到任务工作目录
        work_dir = _task_manager.get_task_dir(task_id)
        output_docx = work_dir / "exports" / "layout_output.docx"
        save_docx(doc, str(output_docx))

        _task_manager.update_meta(
            task_id,
            status="layout_applied",
            layoutOperations=layout_result["operations"],
            layoutTotalChanges=layout_result["totalChanges"],
        )

        return _success_response({
            "taskId": task_id,
            "operations": layout_result["operations"],
            "totalChanges": layout_result["totalChanges"],
            "outputPath": str(output_docx),
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 5: export_document_to_format
# ============================================================================
@mcp.tool()
def export_document_to_format(
    task_id: str, target_format: str, output_path: str = ""
) -> dict:
    """导出文档到指定格式（MVP 仅支持 docx）。

    Args:
        task_id: 任务 ID。
        target_format: 目标格式（"docx" / "pdf" / "latex" / "html"）。
        output_path: 可选的自定义输出路径，为空时使用任务工作目录。
    """
    try:
        target_format_lower = target_format.lower().strip()

        # Phase 2/3 格式：显式返回错误
        if target_format_lower in ("pdf", "latex", "html"):
            return _error_response(
                "UNSUPPORTED_FORMAT",
                f"{target_format} 导出将在 Phase 2/3 中实现。当前 MVP 仅支持 docx。",
            )

        if target_format_lower != "docx":
            return _error_response(
                "UNSUPPORTED_FORMAT",
                f"不支持的目标格式: {target_format}。MVP 仅支持 docx。",
            )

        doc, meta = _get_task_doc(task_id)

        # 确定输出路径
        if output_path:
            dest = output_path
            # 安全检查: 禁止路径遍历攻击
            if ".." in dest.replace("\\", "/").split("/"):
                return _error_response(
                    "PATH_TRAVERSAL", "输出路径包含非法的路径遍历字符"
                )
        else:
            work_dir = _task_manager.get_task_dir(task_id)
            dest = str(work_dir / "exports" / "exported_output.docx")

        # 如果之前已经应用了排版，使用排版后的文档
        work_dir = _task_manager.get_task_dir(task_id)
        layout_output = work_dir / "exports" / "layout_output.docx"
        if layout_output.exists():
            doc = read_docx(str(layout_output))

        export_to_docx(doc, dest)
        _task_manager.update_meta(task_id, status="exported", exportFormat="docx", exportPath=dest)

        return _success_response({
            "taskId": task_id,
            "format": "docx",
            "outputPath": dest,
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 6: query_task_status
# ============================================================================
@mcp.tool()
def query_task_status(task_id: str) -> dict:
    """查询任务状态与产物路径。

    返回任务元数据、当前状态、可用产物文件列表。

    Args:
        task_id: 任务 ID。
    """
    try:
        if not _task_manager.task_exists(task_id):
            return _error_response("TASK_NOT_FOUND", f"任务 {task_id} 不存在")

        meta = _task_manager.get_meta(task_id)
        work_dir = _task_manager.get_task_dir(task_id)

        # 收集产物路径
        artifacts: dict[str, str | None] = {}

        precheck_file = work_dir / "precheck_result.json"
        artifacts["precheckResult"] = str(precheck_file) if precheck_file.exists() else None

        report_md = work_dir / "exports" / "layout_report.md"
        artifacts["reportMarkdown"] = str(report_md) if report_md.exists() else None

        layout_output = work_dir / "exports" / "layout_output.docx"
        artifacts["layoutOutput"] = str(layout_output) if layout_output.exists() else None

        exported_file = work_dir / "exports" / "exported_output.docx"
        artifacts["exportedOutput"] = str(exported_file) if exported_file.exists() else None

        # 段落分片统计
        shard_count = 0
        page_index = 0
        while _task_manager.load_paragraph_chunk(task_id, page_index) is not None:
            shard_count += 1
            page_index += 1
        artifacts["structureShards"] = shard_count if shard_count > 0 else None

        return _success_response({
            "taskId": task_id,
            "status": meta.get("status", "unknown"),
            "sourcePath": meta.get("sourcePath", ""),
            "createdAt": meta.get("createdAt", ""),
            "updatedAt": meta.get("updatedAt", ""),
            "expiresAt": meta.get("expiresAt", ""),
            "metadata": {
                k: v
                for k, v in meta.items()
                if k not in ("taskId", "status", "sourcePath", "createdAt", "updatedAt", "expiresAt")
            },
            "artifacts": artifacts,
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 工具 7: generate_layout_report（修复 C6）
# ============================================================================
@mcp.tool()
def generate_layout_report(task_id: str, report_format: str = "markdown") -> dict:
    """排版报告生成。

    从任务中间产物生成排版处理报告。

    Args:
        task_id: 任务 ID。
        report_format: "markdown" 或 "txt"。
    """
    try:
        if not _task_manager.task_exists(task_id):
            return _error_response("TASK_NOT_FOUND", f"任务不存在: {task_id}")

        report_path = generate_report(task_id, _task_manager, report_format)
        return _success_response({
            "taskId": task_id,
            "reportPath": report_path,
            "reportFormat": report_format,
        })
    except LayoutError as e:
        return _error_response(e.error_code.value, e.message)
    except Exception as e:
        return _error_response("INTERNAL_ERROR", str(e))


# ============================================================================
# 入口
# ============================================================================
if __name__ == "__main__":
    mcp.run()
