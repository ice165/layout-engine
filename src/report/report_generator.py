"""报告生成 — 从任务中间产物生成可读报告。"""
from __future__ import annotations

from pathlib import Path

from src.error_codes import ErrorCode, LayoutError
from src.task_manager import TaskManager


def generate_report(
    task_id: str, task_manager: TaskManager, fmt: str = "md"
) -> Path:
    """读取任务中间产物，生成排版报告。

    Args:
        task_id: 任务 ID。
        task_manager: TaskManager 实例。
        fmt: 输出格式，"md"（Markdown）或 "txt"（纯文本）。

    Returns:
        生成的报告文件路径。

    Raises:
        FileNotFoundError: 当任务不存在时。
    """
    if not task_manager.task_exists(task_id):
        raise FileNotFoundError(
            f"[{ErrorCode.TASK_NOT_FOUND.value}] 任务 {task_id} 不存在"
        )

    meta = task_manager.get_meta(task_id)
    status = meta.get("status", "unknown")
    source = meta.get("sourcePath", "unknown")

    # 收集段落统计
    paragraph_count = 0
    heading_count = 0
    table_count = 0
    image_count = 0
    recommended_mode = "unknown"
    total_score = 0

    # 尝试加载段落分片
    page_index = 0
    while True:
        chunk = task_manager.load_paragraph_chunk(task_id, page_index)
        if chunk is None:
            break
        paragraphs = chunk.get("paragraphs", [])
        paragraph_count += len(paragraphs)
        heading_count += sum(
            1 for p in paragraphs if p.get("resolvedType") == "heading"
        )
        page_index += 1

    # 尝试加载预检结果
    precheck = task_manager.load_json(task_id, "precheck_result.json")
    if precheck:
        recommended_mode = precheck.get("recommendedMode", "unknown")
        total_score = precheck.get("totalScore", 0)
        stats = precheck.get("basicStats", {})
        table_count = stats.get("tableCount", 0)
        image_count = stats.get("imageCount", 0)

    # 生成报告内容
    if fmt == "md":
        content = _build_markdown(
            task_id=task_id,
            status=status,
            source=source,
            paragraph_count=paragraph_count,
            heading_count=heading_count,
            table_count=table_count,
            image_count=image_count,
            recommended_mode=recommended_mode,
            total_score=total_score,
        )
        ext = ".md"
    else:
        content = _build_text(
            task_id=task_id,
            status=status,
            source=source,
            paragraph_count=paragraph_count,
            heading_count=heading_count,
            table_count=table_count,
            image_count=image_count,
            recommended_mode=recommended_mode,
            total_score=total_score,
        )
        ext = ".txt"

    exports_dir = task_manager.get_task_dir(task_id) / "exports"
    report_path = exports_dir / f"layout_report{ext}"
    report_path.write_text(content, encoding="utf-8")
    return report_path


def _build_markdown(**kwargs: object) -> str:
    """构建 Markdown 格式报告。"""
    task_id = str(kwargs["task_id"])
    status = str(kwargs["status"])
    source = str(kwargs["source"])
    paragraph_count = int(kwargs["paragraph_count"])
    heading_count = int(kwargs["heading_count"])
    table_count = int(kwargs["table_count"])
    image_count = int(kwargs["image_count"])
    recommended_mode = str(kwargs["recommended_mode"])
    total_score = int(kwargs["total_score"])

    lines = [
        "# 文档排版报告",
        "",
        f"**任务 ID:** `{task_id}`",
        f"**状态:** {status}",
        f"**源文件:** {source}",
        "",
        "## 预检评分",
        "",
        f"- **总分:** {total_score}/100",
        f"- **推荐模式:** {recommended_mode}",
        "",
        "## 结构统计",
        "",
        f"| 指标 | 数量 |",
        f"|------|------|",
        f"| 总段落数 | {paragraph_count} |",
        f"| 标题数 | {heading_count} |",
        f"| 表格数 | {table_count} |",
        f"| 图片数 | {image_count} |",
    ]
    return "\n".join(lines) + "\n"


def _build_text(**kwargs: object) -> str:
    """构建纯文本格式报告。"""
    task_id = str(kwargs["task_id"])
    status = str(kwargs["status"])
    source = str(kwargs["source"])
    paragraph_count = int(kwargs["paragraph_count"])
    heading_count = int(kwargs["heading_count"])
    table_count = int(kwargs["table_count"])
    image_count = int(kwargs["image_count"])
    recommended_mode = str(kwargs["recommended_mode"])
    total_score = int(kwargs["total_score"])

    lines = [
        "文档排版报告",
        "=" * 20,
        "",
        f"任务 ID: {task_id}",
        f"状态: {status}",
        f"源文件: {source}",
        "",
        "预检评分",
        "-" * 10,
        f"总分: {total_score}/100",
        f"推荐模式: {recommended_mode}",
        "",
        "结构统计",
        "-" * 10,
        f"总段落数: {paragraph_count}",
        f"标题数: {heading_count}",
        f"表格数: {table_count}",
        f"图片数: {image_count}",
    ]
    return "\n".join(lines) + "\n"
