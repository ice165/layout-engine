"""排版引擎 — L1+L2 操作 + headingFallback (v3.1 NEW)。

L1（全局统一操作）：
  - apply_font_uniform: 统一字体/字号
  - apply_spacing_uniform: 统一般间距
  - apply_alignment_uniform: 统一对齐方式
  - apply_table_borders: 统一表格边框
  - normalize_full_half_width: 全角→半角转换

L2（局部清理操作）：
  - merge_consecutive_blank_lines: 合并连续空段落
  - trim_paragraph_edges: 去除段落首尾空白
  - merge_adjacent_runs: 合并相邻同格式 run
  - convert_manual_indent_to_para_indent: 手动缩进→段落缩进

v3.1 NEW:
  - apply_heading_fallback(doc, style_config) -> int:
      - strategy "inherit_parent" (default):
        heading4~6 从上个已配置级别继承，字号每级 -2pt，最小 9pt。
        同时继承中文字体。
      - strategy "preserve_original": 不做任何修改，返回 0。

编排：
  - apply_layout(doc, style_config) -> dict: 按序调用以上所有函数。
"""
from __future__ import annotations

import re
from typing import Any

from docx import Document
from docx.shared import Pt, Cm, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.oxml import OxmlElement


# ============================================================================
# 内部辅助
# ============================================================================

_ALIGN_NAME_TO_ENUM = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}

# 标题样式名 → 级别映射
_HEADING_STYLE_LEVEL: dict[str, int] = {}
for _i in range(1, 7):
    _HEADING_STYLE_LEVEL[f"Heading {_i}"] = _i
    _HEADING_STYLE_LEVEL[f"heading {_i}"] = _i
    _HEADING_STYLE_LEVEL[f"标题 {_i}"] = _i
    _HEADING_STYLE_LEVEL[f"标题{_i}"] = _i
    _HEADING_STYLE_LEVEL[f"Head {_i}"] = _i
    _HEADING_STYLE_LEVEL[f"head {_i}"] = _i
    _HEADING_STYLE_LEVEL[f"Title {_i}"] = _i


def _get_heading_level(style_name: str) -> int:
    """从样式名获取标题级别 (1-6)，非标题返回 0。"""
    return _HEADING_STYLE_LEVEL.get(style_name.strip() if style_name else "", 0)


def _is_body_paragraph(style_name: str, style_config: dict) -> bool:
    """判断段落是否应按照 body 样式处理（非标题）。"""
    level = _get_heading_level(style_name)
    return level == 0


def _para_is_heading(style_name: str, level: int | None = None) -> bool:
    lvl = _get_heading_level(style_name)
    if level is not None:
        return lvl == level
    return lvl >= 1


# ============================================================================
# L1 操作
# ============================================================================

def apply_font_uniform(doc: Document, style_config: dict) -> int:
    """L1: 统一正文字体、西文字体、字号、颜色。

    处理所有段落（正文 + 标题），按 style_config 匹配：
      - body 段落 → body 配置
      - Heading 1~6 段落 → heading1~6 配置（如存在），否则跳过
      - 颜色归一化为黑色 (000000)，仅当 run 无显式颜色时设置默认

    Returns:
        修改的 run 数量。
    """
    body_cfg = style_config.get("body", {})

    count = 0
    for para in doc.paragraphs:
        style_name = para.style.name if para.style else ""

        # 确定该段落的目标配置
        level = _get_heading_level(style_name)
        if level >= 1:
            key = f"heading{level}"
            target_cfg = style_config.get(key, None)
            if target_cfg is None:
                continue  # 无此标题配置 → 跳过（由 headingFallback 处理）
        else:
            target_cfg = body_cfg

        chinese_font = target_cfg.get("chineseFontName", "")
        western_font = target_cfg.get("westernFontName", "")
        font_size = target_cfg.get("fontSize", None)

        for run in para.runs:
            rPr = run._element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.insert(0, rFonts)
            if chinese_font:
                rFonts.set(qn("w:eastAsia"), chinese_font)
            if western_font:
                rFonts.set(qn("w:ascii"), western_font)
                rFonts.set(qn("w:hAnsi"), western_font)
            if font_size is not None:
                run.font.size = Pt(font_size)

            # 颜色归一化：仅当无显式颜色时设为黑色
            color_elem = rPr.find(qn("w:color"))
            if color_elem is None:
                color_elem = OxmlElement("w:color")
                rPr.append(color_elem)
                color_elem.set(qn("w:val"), "000000")

            count += 1

    return count


def apply_spacing_uniform(doc: Document, style_config: dict) -> int:
    """L1: 统一正文段落间距（行距、段前、段后）。

    仅处理 body 段落。

    Returns:
        修改的段落数量。
    """
    body_cfg = style_config.get("body", {})
    line_spacing = body_cfg.get("lineSpacing", None)
    space_before = body_cfg.get("spaceBefore", None)
    space_after = body_cfg.get("spaceAfter", None)

    count = 0
    for para in doc.paragraphs:
        if not _is_body_paragraph(para.style.name if para.style else "", style_config):
            continue
        pf = para.paragraph_format
        if line_spacing is not None:
            pf.line_spacing = float(line_spacing)
        if space_before is not None:
            pf.space_before = Pt(float(space_before))
        if space_after is not None:
            pf.space_after = Pt(float(space_after))
        count += 1
    return count


def apply_alignment_uniform(doc: Document, style_config: dict) -> int:
    """L1: 统一正文段落对齐方式。

    Returns:
        修改的段落数量。
    """
    body_cfg = style_config.get("body", {})
    alignment = body_cfg.get("alignment", "left")
    align_enum = _ALIGN_NAME_TO_ENUM.get(alignment, WD_ALIGN_PARAGRAPH.LEFT)

    count = 0
    for para in doc.paragraphs:
        if not _is_body_paragraph(para.style.name if para.style else "", style_config):
            continue
        para.alignment = align_enum
        count += 1
    return count


def apply_table_borders(doc: Document, border_size: int = 4, border_color: str = "000000", style_config: dict | None = None) -> int:
    """L1: 为所有表格单元格设置统一边框 + 字体样式。

    从 style_config.table 读取配置（如存在）：
      - chineseFontName / westernFontName → 单元格字体
      - fontSize → 单元格字号
      - headerBold → 首行加粗

    Args:
        border_size: 边框宽度 (eighths of a point, 4 = 0.5pt)
        border_color: 边框颜色 (hex)
        style_config: 样式配置（可选）

    Returns:
        设置的单元格数量。
    """
    table_cfg = (style_config or {}).get("table", {})
    table_font_cn = table_cfg.get("chineseFontName", "")
    table_font_ws = table_cfg.get("westernFontName", "")
    table_font_size = table_cfg.get("fontSize", None)
    header_bold = table_cfg.get("headerBold", False)

    count = 0
    for table in doc.tables:
        # 设置表格级边框
        tbl = table._tbl
        tblPr = tbl.find(qn("w:tblPr"))
        if tblPr is None:
            tblPr = OxmlElement("w:tblPr")
            tbl.insert(0, tblPr)
        tblBorders = tblPr.find(qn("w:tblBorders"))
        if tblBorders is None:
            tblBorders = OxmlElement("w:tblBorders")
            tblPr.append(tblBorders)

        for border_name in ("top", "left", "bottom", "right", "insideH", "insideV"):
            bx = tblBorders.find(qn(f"w:{border_name}"))
            if bx is None:
                bx = OxmlElement(f"w:{border_name}")
                tblBorders.append(bx)
            bx.set(qn("w:val"), "single")
            bx.set(qn("w:sz"), str(border_size))
            bx.set(qn("w:color"), border_color)

        # 单元格级边框 + 字体
        for row_idx, row in enumerate(table.rows):
            for cell in row.cells:
                tc = cell._tc
                tcPr = tc.find(qn("w:tcPr"))
                if tcPr is None:
                    tcPr = OxmlElement("w:tcPr")
                    tc.insert(0, tcPr)
                tcBorders = tcPr.find(qn("w:tcBorders"))
                if tcBorders is None:
                    tcBorders = OxmlElement("w:tcBorders")
                    tcPr.append(tcBorders)
                for border_name in ("top", "left", "bottom", "right"):
                    bx = tcBorders.find(qn(f"w:{border_name}"))
                    if bx is None:
                        bx = OxmlElement(f"w:{border_name}")
                        tcBorders.append(bx)
                    bx.set(qn("w:val"), "single")
                    bx.set(qn("w:sz"), str(border_size))
                    bx.set(qn("w:color"), border_color)

                # 应用表格字体样式
                for para in cell.paragraphs:
                    for run in para.runs:
                        if table_font_size is not None:
                            run.font.size = Pt(table_font_size)
                        if table_font_cn or table_font_ws:
                            rPr = run._element.get_or_add_rPr()
                            rFonts = rPr.find(qn("w:rFonts"))
                            if rFonts is None:
                                rFonts = OxmlElement("w:rFonts")
                                rPr.insert(0, rFonts)
                            if table_font_cn:
                                rFonts.set(qn("w:eastAsia"), table_font_cn)
                            if table_font_ws:
                                rFonts.set(qn("w:ascii"), table_font_ws)
                                rFonts.set(qn("w:hAnsi"), table_font_ws)
                        # 首行加粗
                        if header_bold and row_idx == 0:
                            run.font.bold = True

                count += 1
    return count


def normalize_full_half_width(doc: Document) -> int:
    """L1: 将全角字母、数字、符号转换为半角。

    转换范围:
      - 全角字母: Ａ-Ｚ (U+FF21-U+FF3A) → A-Z
      - 全角字母: ａ-ｚ (U+FF41-U+FF5A) → a-z
      - 全角数字: ０-９ (U+FF10-U+FF19) → 0-9
      - 全角空格: U+3000 → U+0020

    Returns:
        修改的 run 数量。
    """
    count = 0
    for para in doc.paragraphs:
        for run in para.runs:
            text = run.text
            if not text:
                continue
            new_text = _normalize_width(text)
            if new_text != text:
                run.text = new_text
                count += 1
    return count


def _normalize_width(text: str) -> str:
    """将全角 ASCII 字符转换回半角。"""
    result = []
    for ch in text:
        code = ord(ch)
        # 全角字母 A-Z
        if 0xFF21 <= code <= 0xFF3A:
            result.append(chr(code - 0xFF21 + ord("A")))
        # 全角字母 a-z
        elif 0xFF41 <= code <= 0xFF5A:
            result.append(chr(code - 0xFF41 + ord("a")))
        # 全角数字 0-9
        elif 0xFF10 <= code <= 0xFF19:
            result.append(chr(code - 0xFF10 + ord("0")))
        # 全角空格
        elif code == 0x3000:
            result.append(" ")
        else:
            result.append(ch)
    return "".join(result)


# ============================================================================
# L2 操作
# ============================================================================

def merge_consecutive_blank_lines(doc: Document, max_consecutive: int = 1) -> int:
    """L2: 合并连续空段落（保留首段空行，删除后续连续空行）。

    空段落定义: 无文本内容且无图片。

    Args:
        max_consecutive: 允许的最大连续空段落数 (默认 1)

    Returns:
        删除的段落数量。
    """
    removed = 0
    consecutive_blanks = 0
    paras_to_remove = []

    for para in doc.paragraphs:
        text = para.text.strip() if para.text else ""
        has_image = len(para._element.findall(
            f"{{http://schemas.openxmlformats.org/wordprocessingml/2006/main}}r/"
            f"{{http://schemas.openxmlformats.org/wordprocessingml/2006/main}}drawing"
        )) > 0

        if not text and not has_image:
            consecutive_blanks += 1
            if consecutive_blanks > max_consecutive:
                paras_to_remove.append(para)
                removed += 1
        else:
            consecutive_blanks = 0

    # 从文档中删除
    for para in paras_to_remove:
        p_element = para._element
        p_element.getparent().remove(p_element)

    return removed


def trim_paragraph_edges(doc: Document) -> int:
    """L2: 去除每个段落首尾的空白字符（仅处理首尾 run）。

    - 首 run 去除左侧空白
    - 末 run 去除右侧空白
    - 如果 run 变为空字符串，删除该 run

    Returns:
        修改的 run 数量。
    """
    count = 0
    for para in doc.paragraphs:
        if not para.runs:
            continue
        # 首 run: 去除左侧空白
        first_run = para.runs[0]
        old_text = first_run.text
        new_text = old_text.lstrip() if old_text else ""
        if new_text != old_text:
            first_run.text = new_text
            count += 1
        # 末 run: 去除右侧空白
        last_run = para.runs[-1]
        if len(para.runs) > 1 or last_run is not first_run:
            old_text = last_run.text
            new_text = old_text.rstrip() if old_text else ""
            if new_text != old_text:
                last_run.text = new_text
                count += 1
        else:
            old_text = first_run.text
            new_text = old_text.rstrip() if old_text else ""
            if new_text != old_text:
                first_run.text = new_text
                count += 1
    return count


def merge_adjacent_runs(doc: Document) -> int:
    """L2: 合并相邻且格式相同的 run（同一段落内）。

    判断"格式相同"的条件:
      - 字体名 (eastAsia) 相同
      - 字号相同
      - 粗体/斜体/下划线相同

    Returns:
        合并消除的 run 数量。
    """
    merged = 0
    for para in doc.paragraphs:
        if len(para.runs) < 2:
            continue
        new_runs = []
        current = para.runs[0]
        for run in para.runs[1:]:
            if _runs_have_same_format(current, run):
                # 合并: 拼接文本
                current.text = (current.text or "") + (run.text or "")
                # 从 XML 中删除 run 元素
                run._element.getparent().remove(run._element)
                merged += 1
            else:
                new_runs.append(current)
                current = run
        new_runs.append(current)
    return merged


def _runs_have_same_format(r1, r2) -> bool:
    """判断两个 run 的格式是否相同。"""
    # 字号
    if r1.font.size != r2.font.size:
        return False
    # 粗体/斜体/下划线
    if bool(r1.font.bold) != bool(r2.font.bold):
        return False
    if bool(r1.font.italic) != bool(r2.font.italic):
        return False
    if bool(r1.font.underline) != bool(r2.font.underline):
        return False
    # 字体名 (eastAsia)
    rPr1 = r1._element.rPr
    rPr2 = r2._element.rPr
    ea1 = ""
    ea2 = ""
    if rPr1 is not None:
        fe = rPr1.find(qn("w:rFonts"))
        if fe is not None:
            ea1 = fe.get(qn("w:eastAsia"), "")
    if rPr2 is not None:
        fe = rPr2.find(qn("w:rFonts"))
        if fe is not None:
            ea2 = fe.get(qn("w:eastAsia"), "")
    if ea1 != ea2:
        return False
    return True


def convert_manual_indent_to_para_indent(doc: Document, indent_per_space: float = 0.74) -> int:
    """L2: 将段落开头的连续手动空格转换为 Word 段落首行缩进。

    检测每个段落首个 run 开头的连续半角/全角空格，将其替换为
    paragraph_format.first_line_indent。

    Args:
        indent_per_space: 每个空格对应的缩进字符数 (0.74 chars ≈ 2空格=2字符缩进)

    Returns:
        转换的段落数量。
    """
    count = 0
    for para in doc.paragraphs:
        if not para.runs:
            continue
        first_run = para.runs[0]
        text = first_run.text or ""
        # 计算开头连续空格数（半角 + 全角）
        space_count = 0
        for ch in text:
            if ch == " ":
                space_count += 1
            elif ch == "　":
                space_count += 1  # 全角空格算 1 个
            else:
                break
        if space_count == 0:
            continue
        # 去除首部空格
        stripped = text[space_count:]
        first_run.text = stripped
        # 设置段落首行缩进: 2个空格 ≈ 2字符缩进 (使用 Cm)
        indent_chars = space_count * indent_per_space
        # 使用 Emu 设置 (1pt = 12700 emu, 近似)
        # 对于中文文档，通常 2 个字符缩进 ≈ 0.74 cm
        para.paragraph_format.first_line_indent = Cm(indent_chars)
        count += 1
    return count


# ============================================================================
# headingFallback (v3.1 NEW)
# ============================================================================

def apply_heading_fallback(doc: Document, style_config: dict) -> int:
    """v3.1: 为未在 style_config 中配置的 heading4~6 应用自动继承样式。

    策略：
      - "inherit_parent" (默认):
        1. 找到 style_config 中已配置的最高 heading 级别 (heading1~6)
        2. 对于级别高于 last_configured 的标题段落:
           fontSize = last_font_size - 2pt × (level - last_configured_level)
           最小 9pt
           eastAsia 字体继承自 last_configured
      - "preserve_original": 不做任何修改，返回 0。

    Args:
        doc: python-docx Document 对象
        style_config: 样式配置字典

    Returns:
        修改的 run 数量。
    """
    fallback = style_config.get("headingFallback", {})
    strategy = fallback.get("strategy", "inherit_parent")

    if strategy == "preserve_original":
        return 0

    # ---- inherit_parent ---- #
    # 1. 找到最后已配置的 heading 级别（从 6 往下找）
    last_configured_level = 0
    last_font_size = 12.0
    last_chinese_font = "黑体"
    for lvl in range(6, 0, -1):
        key = f"heading{lvl}"
        if key in style_config and "fontSize" in style_config[key]:
            last_configured_level = lvl
            last_font_size = style_config[key]["fontSize"]
            last_chinese_font = style_config[key].get("chineseFontName", "黑体")
            break

    if last_configured_level == 0:
        return 0

    # 2. 遍历所有段落，对未配置标题应用继承
    count = 0
    HEADING_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    for para in doc.paragraphs:
        style_name = para.style.name if para.style else ""
        level = _get_heading_level(style_name)

        # 跳过 body、已配置标题、无级别段落
        if level <= last_configured_level:
            continue

        # 计算继承字号（每低一级 -2pt，最小 9pt）
        decrement = (level - last_configured_level) * 2
        target_size = max(9.0, last_font_size - decrement)

        # 更新每个 run
        for run in para.runs:
            run.font.size = Pt(target_size)
            # 设置中文字体
            rPr = run._element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                rFonts = OxmlElement("w:rFonts")
                rPr.insert(0, rFonts)
            rFonts.set(qn("w:eastAsia"), last_chinese_font)
            count += 1

    return count


# ============================================================================
# 编排器
# ============================================================================

def apply_layout(doc: Document, style_config: dict) -> dict:
    """按序执行所有 L1 + L2 操作，末尾调用 headingFallback。

    执行顺序:
      1. L1: normalize_full_half_width  (字符归一化优先)
      2. L2: trim_paragraph_edges       (清理首尾空白)
      3. L2: convert_manual_indent_to_para_indent
      4. L2: merge_adjacent_runs        (合并后便于后续统一)
      5. L1: apply_font_uniform         (字体/字号统一)
      6. L1: apply_spacing_uniform      (间距统一)
      7. L1: apply_alignment_uniform    (对齐统一)
      8. L1: apply_table_borders        (表格边框)
      9. L2: merge_consecutive_blank_lines
     10. apply_heading_fallback         (v3.1 标题继承)

    Args:
        doc: python-docx Document 对象
        style_config: 样式配置字典

    Returns:
        {"operations": {...}, "totalChanges": int}
    """
    ops: dict[str, int] = {}

    ops["fullHalfWidth"] = normalize_full_half_width(doc)
    ops["trimEdges"] = trim_paragraph_edges(doc)
    ops["convertIndent"] = convert_manual_indent_to_para_indent(doc)
    ops["mergeRuns"] = merge_adjacent_runs(doc)
    ops["fontUniform"] = apply_font_uniform(doc, style_config)
    ops["spacingUniform"] = apply_spacing_uniform(doc, style_config)
    ops["alignmentUniform"] = apply_alignment_uniform(doc, style_config)
    ops["tableBorders"] = apply_table_borders(doc, style_config=style_config)
    ops["mergeBlankLines"] = merge_consecutive_blank_lines(doc)
    ops["headingFallback"] = apply_heading_fallback(doc, style_config)

    total = sum(ops.values())
    return {"operations": ops, "totalChanges": total}
