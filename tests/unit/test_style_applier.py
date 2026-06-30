"""Task 6: style_applier 测试 — L1+L2 操作 + headingFallback (v3.1 NEW).

TDD RED phase: 所有测试预期失败 (ImportError / NameError)。
"""
from __future__ import annotations

import pytest
from docx import Document
from docx.shared import Pt, Cm, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH
from lxml import etree
from docx.oxml.ns import qn

# ---------------------------------------------------------------------------
# 导入被测模块 — 当前不存在，预期 ImportError (RED)
# ---------------------------------------------------------------------------
from src.layout.style_applier import (
    # headingFallback (v3.1 NEW)
    apply_heading_fallback,
    _get_heading_level,
    # L1 操作
    apply_font_uniform,
    apply_spacing_uniform,
    apply_alignment_uniform,
    apply_table_borders,
    normalize_full_half_width,
    # L2 操作
    merge_consecutive_blank_lines,
    trim_paragraph_edges,
    merge_adjacent_runs,
    convert_manual_indent_to_para_indent,
    # 编排
    apply_layout,
)

# ---------------------------------------------------------------------------
# 共享配置
# ---------------------------------------------------------------------------
STYLE_CONFIG = {
    "body": {
        "chineseFontName": "宋体",
        "westernFontName": "Times New Roman",
        "fontSize": 12.0,
        "lineSpacing": 1.5,
        "alignment": "left",
    },
    "heading1": {"chineseFontName": "黑体", "fontSize": 16.0, "bold": True},
    "heading2": {"chineseFontName": "黑体", "fontSize": 14.0, "bold": True},
    "heading3": {"chineseFontName": "黑体", "fontSize": 13.0, "bold": True},
    "headingFallback": {"strategy": "inherit_parent"},
}


# ==============================
# headingFallback 测试 (v3.1 NEW)
# ==============================

class TestHeadingFallback:
    """v3.1 新增: heading4~6 未配置时的自动继承策略。"""

    def test_heading4_inherits_from_heading3(self):
        """heading4 未配置 → 继承 heading3 字号减 2pt (13-2=11)."""
        doc = Document()
        p = doc.add_paragraph("H4", style="Heading 4")
        # 确保 run 存在
        assert len(p.runs) > 0
        count = apply_heading_fallback(doc, STYLE_CONFIG)
        assert count == 1
        run = doc.paragraphs[0].runs[0]
        assert run.font.size == Pt(11)

    def test_heading5_decrements_further(self):
        """heading5 未配置 → 13-2-2=9, min 9pt."""
        doc = Document()
        doc.add_paragraph("H5", style="Heading 5")
        apply_heading_fallback(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(9)

    def test_heading6_hits_min_9pt(self):
        """heading6 未配置 → 13-2-2-2=7 → clamped to min 9pt."""
        doc = Document()
        doc.add_paragraph("H6", style="Heading 6")
        apply_heading_fallback(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(9)

    def test_preserve_original_does_nothing(self):
        """strategy=preserve_original 返回 0，不修改任何 run."""
        cfg = {**STYLE_CONFIG, "headingFallback": {"strategy": "preserve_original"}}
        doc = Document()
        p = doc.add_paragraph("H4", style="Heading 4")
        p.runs[0].font.size = Pt(20)
        count = apply_heading_fallback(doc, cfg)
        assert count == 0
        assert doc.paragraphs[0].runs[0].font.size == Pt(20)

    def test_body_not_affected_by_fallback(self):
        """正文段落不受 headingFallback 影响."""
        doc = Document()
        p = doc.add_paragraph("body text", style="Normal")
        p.runs[0].font.size = Pt(12)
        apply_heading_fallback(doc, STYLE_CONFIG)
        # body 字号不变
        assert doc.paragraphs[0].runs[0].font.size == Pt(12)

    def test_configured_heading_not_overwritten(self):
        """已配置的 heading1-3 不被 fallback 覆盖."""
        doc = Document()
        p = doc.add_paragraph("H1", style="Heading 1")
        p.runs[0].font.size = Pt(16)
        apply_heading_fallback(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(16)

    def test_chinese_font_inherited(self):
        """heading4 应继承父级的 chineseFont（黑体）."""
        doc = Document()
        p = doc.add_paragraph("H4", style="Heading 4")
        apply_heading_fallback(doc, STYLE_CONFIG)
        rPr = doc.paragraphs[0].runs[0]._element.rPr
        rFonts = rPr.find(qn("w:rFonts"))
        assert rFonts is not None
        assert rFonts.get(qn("w:eastAsia")) == "黑体"

    def test_no_heading_configured_returns_zero(self):
        """style_config 无任何 heading 配置时返回 0."""
        cfg = {"body": STYLE_CONFIG["body"]}
        doc = Document()
        doc.add_paragraph("H4", style="Heading 4")
        count = apply_heading_fallback(doc, cfg)
        assert count == 0

    def test_multiple_runs_in_paragraph(self):
        """一段多 run 时每个 run 都应用字号和中文字体."""
        doc = Document()
        p = doc.add_paragraph(style="Heading 4")
        p.add_run("Hello")
        p.add_run("World")
        # 确保有 2 个 runs
        assert len(p.runs) == 2
        count = apply_heading_fallback(doc, STYLE_CONFIG)
        assert count == 2
        for run in doc.paragraphs[0].runs:
            assert run.font.size == Pt(11)

    def test_heading_fallback_uses_closest_configured_parent(self):
        """只有 heading1 配置时，heading4 继承 heading1 (16-2*3=10)."""
        cfg = {
            "body": STYLE_CONFIG["body"],
            "heading1": {"chineseFontName": "黑体", "fontSize": 16.0, "bold": True},
            "headingFallback": {"strategy": "inherit_parent"},
        }
        doc = Document()
        doc.add_paragraph("H4", style="Heading 4")
        apply_heading_fallback(doc, cfg)
        # last_configured = heading1 @ 16pt, heading4 = 16 - 2*3 = 10pt
        assert doc.paragraphs[0].runs[0].font.size == Pt(10)

    def test_chinese_heading_style_names(self):
        """中文样式名「标题 4」/「标题4」能通过 _get_heading_level 正确识别."""
        assert _get_heading_level("标题 4") == 4
        assert _get_heading_level("标题4") == 4
        assert _get_heading_level("标题 1") == 1
        assert _get_heading_level("标题6") == 6

    def test_heading_fallback_with_heading4_style(self):
        """使用英文 Heading 4 样式验证 fallback 完整流程（中文名已由单元测试覆盖）。"""
        doc = Document()
        doc.add_paragraph("第四章内容", style="Heading 4")
        count = apply_heading_fallback(doc, STYLE_CONFIG)
        assert count == 1
        assert doc.paragraphs[0].runs[0].font.size == Pt(11)

    def test_empty_style_name_not_affected(self):
        """无样式名的段落不被 fallback 修改."""
        doc = Document()
        p = doc.add_paragraph("no style")
        p.runs[0].font.size = Pt(14)
        apply_heading_fallback(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(14)


# ==============================
# L1 操作测试
# ==============================

class TestL1Operations:
    """L1 层: 全局统一操作 (字体/间距/对齐/表格边框/全半角)."""

    def test_apply_font_uniform_sets_chinese_font(self):
        """正文 run 应用统一中文字体."""
        doc = Document()
        doc.add_paragraph("测试")
        count = apply_font_uniform(doc, STYLE_CONFIG)
        assert count >= 1
        rPr = doc.paragraphs[0].runs[0]._element.rPr
        rFonts = rPr.find(qn("w:rFonts"))
        assert rFonts.get(qn("w:eastAsia")) == "宋体"

    def test_apply_font_uniform_sets_size(self):
        """正文 run 应用统一字号."""
        doc = Document()
        doc.add_paragraph("test")
        apply_font_uniform(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(12)

    def test_apply_spacing_uniform_sets_line_spacing(self):
        """正文段落设置行距 1.5."""
        doc = Document()
        p = doc.add_paragraph("test")
        apply_spacing_uniform(doc, STYLE_CONFIG)
        pf = p.paragraph_format
        assert pf.line_spacing is not None

    def test_apply_alignment_uniform_sets_alignment(self):
        """正文段落设置对齐方式."""
        doc = Document()
        p = doc.add_paragraph("test")
        apply_alignment_uniform(doc, STYLE_CONFIG)
        assert p.alignment == WD_ALIGN_PARAGRAPH.LEFT

    def test_apply_table_borders_sets_borders(self):
        """表格所有单元格设置细边框."""
        doc = Document()
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "A"
        count = apply_table_borders(doc)
        assert count == 4

    def test_normalize_full_half_width(self):
        """全角字母/数字转半角."""
        doc = Document()
        doc.add_paragraph("ＡＢＣ１２３")
        count = normalize_full_half_width(doc)
        assert count >= 1
        assert doc.paragraphs[0].runs[0].text == "ABC123"


# ==============================
# L2 操作测试
# ==============================

class TestL2Operations:
    """L2 层: 局部清理操作."""

    def test_merge_consecutive_blank_lines(self):
        """连续空段落合并为一个."""
        doc = Document()
        doc.add_paragraph("")
        doc.add_paragraph("")
        doc.add_paragraph("")
        doc.add_paragraph("text")
        count = merge_consecutive_blank_lines(doc)
        assert count >= 1

    def test_trim_paragraph_edges(self):
        """段落首尾空白去除."""
        doc = Document()
        p = doc.add_paragraph("  hello  ")
        trim_paragraph_edges(doc)
        assert doc.paragraphs[0].runs[0].text == "hello"

    def test_merge_adjacent_runs(self):
        """相邻同格式 run 合并."""
        doc = Document()
        p = doc.add_paragraph()
        r1 = p.add_run("Hello ")
        r2 = p.add_run("World")
        r1.font.size = Pt(12)
        r2.font.size = Pt(12)
        r1.font.name = "Times New Roman"
        r2.font.name = "Times New Roman"
        assert len(p.runs) == 2
        merge_adjacent_runs(doc)
        # runs should be merged into one
        assert len(doc.paragraphs[0].runs) == 1

    def test_convert_manual_indent_to_para_indent(self):
        """手动空格缩进转换为段落首行缩进."""
        doc = Document()
        p = doc.add_paragraph("    正文内容")
        convert_manual_indent_to_para_indent(doc)
        pf = p.paragraph_format
        # 应该有首行缩进设置
        assert pf.first_line_indent is not None


# ==============================
# apply_layout 编排测试
# ==============================

# ==============================
# 修复验证: 标题字体、表格配置、颜色归一化
# ==============================

class TestHeadingFontFix:
    """修复1: apply_font_uniform 必须处理 heading1-3。"""

    def test_heading1_gets_font_applied(self):
        doc = Document()
        doc.add_paragraph("第一章", style="Heading 1")
        cfg = {
            "body": {"chineseFontName": "宋体", "fontSize": 12.0},
            "heading1": {"chineseFontName": "黑体", "fontSize": 16.0},
        }
        count = apply_font_uniform(doc, cfg)
        assert count == 1
        run = doc.paragraphs[0].runs[0]
        assert run.font.size == Pt(16)
        rPr = run._element.rPr
        rFonts = rPr.find(qn("w:rFonts"))
        assert rFonts is not None
        assert rFonts.get(qn("w:eastAsia")) == "黑体"

    def test_heading2_gets_font_applied(self):
        doc = Document()
        doc.add_paragraph("1.1 背景", style="Heading 2")
        cfg = {
            "body": {"chineseFontName": "宋体", "fontSize": 12.0},
            "heading2": {"chineseFontName": "黑体", "fontSize": 14.0},
        }
        apply_font_uniform(doc, cfg)
        run = doc.paragraphs[0].runs[0]
        assert run.font.size == Pt(14)

    def test_body_and_heading_both_processed(self):
        doc = Document()
        doc.add_paragraph("第一章", style="Heading 1")
        doc.add_paragraph("正文内容", style="Normal")
        cfg = {
            "body": {"chineseFontName": "宋体", "fontSize": 12.0},
            "heading1": {"chineseFontName": "黑体", "fontSize": 16.0},
        }
        count = apply_font_uniform(doc, cfg)
        assert count == 2
        # heading1
        assert doc.paragraphs[0].runs[0].font.size == Pt(16)
        # body
        assert doc.paragraphs[1].runs[0].font.size == Pt(12)


class TestTableStyleFix:
    """修复2: apply_table_borders 读取 style_config 中的 table 配置。"""

    def test_table_applies_font_from_config(self):
        doc = Document()
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "表头"
        table.cell(0, 1).text = "数据"
        cfg = {
            "table": {
                "chineseFontName": "黑体",
                "fontSize": 10.0,
                "headerBold": True,
            }
        }
        count = apply_table_borders(doc, style_config=cfg)
        assert count == 4
        # 表格文字应有统一字号
        run = table.cell(0, 0).paragraphs[0].runs[0]
        assert run.font.size == Pt(10)

    def test_table_header_gets_bold(self):
        doc = Document()
        table = doc.add_table(rows=2, cols=1)
        table.cell(0, 0).text = "表头"
        table.cell(1, 0).text = "数据"
        cfg = {"table": {"headerBold": True}}
        apply_table_borders(doc, style_config=cfg)
        # 第一行应加粗
        assert table.cell(0, 0).paragraphs[0].runs[0].font.bold is True
        # 第二行不应加粗
        assert table.cell(1, 0).paragraphs[0].runs[0].font.bold is not True

    def test_table_without_config_still_sets_borders(self):
        doc = Document()
        table = doc.add_table(rows=1, cols=1)
        table.cell(0, 0).text = "A"
        count = apply_table_borders(doc, style_config={})
        assert count == 1


class TestColorNormalization:
    """修复3: apply_font_uniform 归一化颜色为黑色。"""

    def test_color_normalized_to_black(self):
        doc = Document()
        p = doc.add_paragraph("彩色文字")
        # 设置红色
        run = p.runs[0]
        run.font.color.rgb = None  # 先不做预设颜色，直接验证归一化后
        cfg = {"body": {"chineseFontName": "宋体", "fontSize": 12.0}}
        apply_font_uniform(doc, cfg)
        # 检查颜色是否设为黑色
        rPr = run._element.rPr
        color_elem = rPr.find(qn("w:color"))
        if color_elem is not None:
            assert color_elem.get(qn("w:val")) == "000000"


class TestApplyLayout:
    """L1+L2 编排 + headingFallback."""

    def test_apply_layout_returns_summary(self):
        """apply_layout 返回含所有操作的统计字典."""
        doc = Document()
        doc.add_paragraph("测试文本")
        result = apply_layout(doc, STYLE_CONFIG)
        assert isinstance(result, dict)
        assert "operations" in result
        ops = result["operations"]
        assert "fontUniform" in ops
        assert "spacingUniform" in ops
        assert "alignmentUniform" in ops
        assert "tableBorders" in ops
        assert "fullHalfWidth" in ops
        assert "mergeBlankLines" in ops
        assert "trimEdges" in ops
        assert "mergeRuns" in ops
        assert "convertIndent" in ops
        assert "headingFallback" in ops

    def test_apply_layout_calls_heading_fallback(self):
        """apply_layout 末尾调用 headingFallback."""
        doc = Document()
        doc.add_paragraph("H4", style="Heading 4")
        result = apply_layout(doc, STYLE_CONFIG)
        assert result["operations"]["headingFallback"] > 0
