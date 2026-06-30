"""结构解析器 — v3.1 双层标题识别。

双层标题识别 (Dual-Layer Heading Detection):
  第一层: Word 样式匹配 (Heading 1-6, 标题 1-6)
  第二层: 编号模式正则匹配 (第一章, 1.1, 一、, (1), I. 等)

MVP 强制使用 rule 模式，不调用 LLM。
"""
from __future__ import annotations

import re
from typing import Any

from docx import Document

from src.converters.docx_reader import extract_paragraphs, ParaData
from src.task_manager import TaskManager

# ---------------------------------------------------------------------------
# 标题样式名集合（大小写不敏感匹配）
# ---------------------------------------------------------------------------
_HEADING_STYLE_PATTERNS = [
    re.compile(r"^heading\s*(\d+)$", re.IGNORECASE),
    re.compile(r"^标题\s*(\d+)$"),
    re.compile(r"^标题(\d+)$"),
    re.compile(r"^head\s*(\d+)$", re.IGNORECASE),
    re.compile(r"^title\s*(\d+)$", re.IGNORECASE),
]

# ---------------------------------------------------------------------------
# 编号模式 — 正则列表，按优先级排列
# ---------------------------------------------------------------------------
# 格式: (compiled_regex, heading_level_fn_or_int)
# 注意: 所有模式必须用 ^ 锚定开头，防止行内数字误匹配

_NUMBERING_PATTERNS: list[tuple[re.Pattern, Any]] = [
    # 第X章 / 第X节 / 第X部分 → level 1
    (re.compile(r"^第[一二三四五六七八九十\d]+[章节部分篇]"), 1),
    # 多级编号: 1.1.1 → level=点数, 1.1 → level=2, 1. → level=1
    (re.compile(r"^(\d+)(?:\.(\d+))+(?:\.(\d+))*[.\s、]?"), "count_dots"),
    # 单数字 + 点/顿号: 1. 或 1、
    (re.compile(r"^(\d+)[.、．]"), 1),
    # 带括号的数字: (1), （1）
    (re.compile(r"^[（(]\d+[)）]"), 1),
    # 中文数字 + 顿号/点: 一、, 二.
    (re.compile(r"^[一二三四五六七八九十]+[、．.]"), 1),
    # 中文数字 + 括号: （一）, (二)
    (re.compile(r"^[（(][一二三四五六七八九十]+[)）]"), 1),
    # 罗马数字 (仅 I/II/III/IV/V/VI): I. II.
    (re.compile(r"^[IVX]+\.(?=\s)"), 1),
]


def detect_by_numbering_pattern(text: str) -> dict | None:
    """检测段落文本是否匹配编号模式（第二层识别）。

    Args:
        text: 段落文本（去除首尾空白后匹配）

    Returns:
        匹配成功返回 {"type": "heading", "level": int}，否则返回 None。
    """
    stripped = text.strip()
    if not stripped:
        return None

    for pattern, level_spec in _NUMBERING_PATTERNS:
        m = pattern.match(stripped)
        if m:
            if level_spec == "count_dots":
                # 统计 . 的数量 = 层级
                level = stripped[: m.end()].count(".") + 1
            else:
                level = level_spec
            return {"type": "heading", "level": min(level, 6)}
    return None


def detect_heading_by_style(style_name: str) -> int | None:
    """第一层识别: 从 Word 样式名检测标题级别。

    Returns:
        标题级别 1-6，若不是标题样式则返回 None。
    """
    if not style_name:
        return None
    for pattern in _HEADING_STYLE_PATTERNS:
        m = pattern.match(style_name.strip())
        if m:
            level = int(m.group(1))
            return min(level, 6)
    return None


def _para_to_dict(item: ParaData) -> dict:
    """将 ParaData 序列化为 v3.1 paragraphs.json 段落对象。"""
    return {
        "paraId": item.paraId,
        "paraIndex": item.paraIndex,
        "text": item.text,
        "styleNameRaw": item.styleNameRaw,
        "resolvedType": item.resolvedType,
        "resolvedLevel": item.resolvedLevel,
        "confidence": item.confidence,
        "isAmbiguous": item.isAmbiguous,
        "resolvedByLLM": item.resolvedByLLM,
        "llmReasoning": item.llmReasoning,
        "formatFeatures": {
            "fontSize": item.formatFeatures.fontSize,
            "bold": item.formatFeatures.bold,
            "alignment": item.formatFeatures.alignment,
            "firstLineIndent": item.formatFeatures.firstLineIndent,
            "spaceBefore": item.formatFeatures.spaceBefore,
            "spaceAfter": item.formatFeatures.spaceAfter,
        },
        "runs": [
            {
                "text": r.text,
                "bold": r.bold,
                "italic": r.italic,
                "underline": r.underline,
                "fontSize": r.fontSize,
                "fontNameChinese": r.fontNameChinese,
                "fontNameWestern": r.fontNameWestern,
                "color": r.color,
                "superscript": r.superscript,
                "subscript": r.subscript,
            }
            for r in item.runs
        ],
    }


def parse_structure(
    doc: Document,
    task_id: str,
    parse_mode: str,
    task_manager: TaskManager,
) -> dict:
    """解析文档结构，生成 v3.1 格式的 paragraphs.json 分片。

    双层标题识别流程:
      1. 提取段落 (docx_reader.extract_paragraphs)
      2. 对每个段落:
         a. 第一层: 检测 Word 样式 (Heading 1-6 / 标题 1-6)
         b. 第二层: 样式不匹配时回退到编号模式检测
      3. MVP 强制 parseMode=rule
      4. 序列化并保存为分片 JSON

    Args:
        doc: python-docx Document 对象
        task_id: 任务 ID
        parse_mode: 请求的解析模式（MVP 强制改为 rule）
        task_manager: TaskManager 实例

    Returns:
        结果字典，含 taskId / totalParagraphs / parseModeUsed 等。
    """
    # MVP 强制 rule 模式
    effective_mode = "rule"

    # 提取段落
    paragraphs = extract_paragraphs(doc)

    # 双层标题识别
    for item in paragraphs:
        # 第一层: 样式检测
        heading_level = detect_heading_by_style(item.styleNameRaw)
        if heading_level is not None:
            item.resolvedType = "heading"
            item.resolvedLevel = heading_level
            item.confidence = 1.0
            continue

        # 第二层: 编号模式检测
        pattern_result = detect_by_numbering_pattern(item.text)
        if pattern_result is not None:
            item.resolvedType = pattern_result["type"]
            item.resolvedLevel = pattern_result["level"]
            item.confidence = 0.85  # 编号模式置信度略低于样式
            item.isAmbiguous = False
            continue

        # 默认: body
        item.resolvedType = "body"
        item.resolvedLevel = 0
        item.confidence = 0.5

    # 序列化并分片保存
    total = len(paragraphs)
    chunk_size = task_manager.CHUNK_SIZE
    total_shards = max(1, (total + chunk_size - 1) // chunk_size)

    for shard_idx in range(total_shards):
        start = shard_idx * chunk_size
        end = min(start + chunk_size, total)
        chunk_paras = paragraphs[start:end]

        chunk_data = {
            "version": "1.0",
            "taskId": task_id,
            "totalCount": total,
            "shardIndex": shard_idx,
            "shardTotal": total_shards,
            "paragraphs": [_para_to_dict(p) for p in chunk_paras],
        }
        task_manager.save_paragraph_chunk(task_id, shard_idx, chunk_data)

    # 更新 meta
    task_manager.update_meta(
        task_id,
        status="structure_parsed",
        parseMode=effective_mode,
        totalParagraphs=total,
        shardCount=total_shards,
    )

    return {
        "taskId": task_id,
        "parseModeUsed": effective_mode,
        "totalParagraphs": total,
        "shardCount": total_shards,
    }
