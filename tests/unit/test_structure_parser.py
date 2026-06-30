"""structure_parser 单元测试 — v3.1 双层标题识别。"""
from docx import Document
from docx.shared import Pt

from src.analyzer.structure_parser import (
    detect_by_numbering_pattern,
    detect_heading_by_style,
    parse_structure,
)


class TestDetectByNumberingPattern:
    """编号模式识别 — 正则匹配层。"""

    def test_chinese_chapter_heading1(self):
        """第一章 → heading, level=1"""
        r = detect_by_numbering_pattern("第一章 概述")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_chinese_chapter_variant(self):
        """第1章 → heading, level=1"""
        r = detect_by_numbering_pattern("第1章 绪论")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_arabic_section_heading2(self):
        """1.1 → heading, level=2"""
        r = detect_by_numbering_pattern("1.1 背景")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 2

    def test_arabic_top_level_heading1(self):
        """1. → heading, level=1"""
        r = detect_by_numbering_pattern("1. 简介")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_bracketed_number(self):
        """(1) → heading, level=1"""
        r = detect_by_numbering_pattern("(1) 项目说明")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_chinese_number_section(self):
        """一、 → heading, level=1"""
        r = detect_by_numbering_pattern("一、背景介绍")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_chinese_number_subsection(self):
        """（二） → heading, level=1"""
        r = detect_by_numbering_pattern("（二）研究方法")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_multilevel_numbering(self):
        """1.1.1 → heading, level=3"""
        r = detect_by_numbering_pattern("1.1.1 详细说明")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 3

    def test_roman_numeral(self):
        """I. → heading, level=1"""
        r = detect_by_numbering_pattern("I. Introduction")
        assert r is not None
        assert r["type"] == "heading"
        assert r["level"] == 1

    def test_body_text_not_heading(self):
        """普通正文不应匹配为标题。"""
        r = detect_by_numbering_pattern("这是一段普通的正文内容")
        assert r is None

    def test_body_with_inline_number(self):
        """文本中间含数字不应匹配为标题。"""
        r = detect_by_numbering_pattern("测试1.2的数据")
        assert r is None


class TestParseStructure:
    """parse_structure 主函数测试 — v3.1 输出结构。"""

    def test_output_has_v31_fields(self, tmp_task_manager):
        """输出必须包含 v3.1 所有字段。"""
        doc = Document()
        doc.add_paragraph("第一章 概述", style="Heading 1")
        doc.add_paragraph("正文内容", style="Normal")
        tid = tmp_task_manager.create_task("/t.docx")
        result = parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        assert chunk is not None
        assert chunk["version"] == "1.0"
        assert "shardIndex" in chunk
        assert "shardTotal" in chunk
        assert "paragraphs" in chunk

        p0 = chunk["paragraphs"][0]
        assert "runs" in p0
        assert "formatFeatures" in p0
        assert "resolvedByLLM" in p0
        assert "llmReasoning" in p0
        assert "confidence" in p0
        assert "isAmbiguous" in p0

    def test_mvp_forces_rule_mode(self, tmp_task_manager):
        """MVP 强制使用 rule 模式，即使传入 hybrid。"""
        doc = Document()
        doc.add_paragraph("测试段落")
        tid = tmp_task_manager.create_task("/t.docx")
        r = parse_structure(doc, tid, "hybrid", tmp_task_manager)
        assert r["parseModeUsed"] == "rule"

    def test_heading_detected_by_style(self, tmp_task_manager):
        """通过 Word 样式识别标题（第一层）。"""
        doc = Document()
        doc.add_paragraph("标题一", style="Heading 1")
        doc.add_paragraph("标题二", style="Heading 2")
        doc.add_paragraph("正文")
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        paragraphs = chunk["paragraphs"]
        assert paragraphs[0]["resolvedType"] == "heading"
        assert paragraphs[0]["resolvedLevel"] == 1
        assert paragraphs[1]["resolvedType"] == "heading"
        assert paragraphs[1]["resolvedLevel"] == 2
        assert paragraphs[2]["resolvedType"] == "body"

    def test_heading_detected_by_numbering(self, tmp_task_manager):
        """通过编号模式识别标题（第二层）。"""
        doc = Document()
        doc.add_paragraph("第一章 概述")  # 无 Heading 样式
        doc.add_paragraph("1.1 背景")
        doc.add_paragraph("正文")
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        paragraphs = chunk["paragraphs"]
        assert paragraphs[0]["resolvedType"] == "heading"
        assert paragraphs[0]["resolvedLevel"] == 1
        assert paragraphs[1]["resolvedType"] == "heading"
        assert paragraphs[1]["resolvedLevel"] == 2
        assert paragraphs[2]["resolvedType"] == "body"

    def test_style_takes_priority_over_numbering(self, tmp_task_manager):
        """样式识别优先级高于编号模式识别。"""
        doc = Document()
        doc.add_paragraph("1.1 概述", style="Heading 1")
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        # 样式为 Heading 1 → level=1，即使编号看起来像 level=2
        assert chunk["paragraphs"][0]["resolvedLevel"] == 1

    def test_result_contains_task_id(self, tmp_task_manager):
        """返回结果应包含 taskId 和段落计数。"""
        doc = Document()
        doc.add_paragraph("正文一")
        doc.add_paragraph("正文二")
        tid = tmp_task_manager.create_task("/t.docx")
        r = parse_structure(doc, tid, "rule", tmp_task_manager)

        assert r["taskId"] == tid
        assert r["totalParagraphs"] == 2

    def test_heading_style_variants(self, tmp_task_manager):
        """识别多种标题样式命名变体（英文名，集成测试）。"""
        doc = Document()
        doc.add_paragraph("Head1", style="Heading 1")
        doc.add_paragraph("Head2", style="Heading 2")
        doc.add_paragraph("Body")
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        assert chunk["paragraphs"][0]["resolvedType"] == "heading"
        assert chunk["paragraphs"][0]["resolvedLevel"] == 1
        assert chunk["paragraphs"][1]["resolvedType"] == "heading"
        assert chunk["paragraphs"][1]["resolvedLevel"] == 2

    def test_chinese_heading_style_names(self):
        """中国語スタイル命名变体を直接認識。"""
        # "标题 1"（空格分隔）
        assert detect_heading_by_style("标题 1") == 1
        # "标题1"（无缝）
        assert detect_heading_by_style("标题1") == 1
        # "标题 2"
        assert detect_heading_by_style("标题 2") == 2
        # "标题2"
        assert detect_heading_by_style("标题2") == 2
        # "Heading 3"（英文，大小写混合）
        assert detect_heading_by_style("Heading 3") == 3
        # "heading 4"（全小写）
        assert detect_heading_by_style("heading 4") == 4
        # 非标题样式
        assert detect_heading_by_style("Normal") is None
        assert detect_heading_by_style("") is None

    def test_style_name_normal_case_sensitive(self, tmp_task_manager):
        """样式名大小写不敏感匹配。"""
        doc = Document()
        doc.add_paragraph("T1", style="heading 1")  # 小写
        doc.add_paragraph("T2", style="Heading 2")   # 标准大小写
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        assert chunk["paragraphs"][0]["resolvedType"] == "heading"
        assert chunk["paragraphs"][0]["resolvedLevel"] == 1
        assert chunk["paragraphs"][1]["resolvedLevel"] == 2

    def test_para_id_continuous_increment(self, tmp_task_manager):
        """paraId 应连续递增。"""
        doc = Document()
        for i in range(5):
            doc.add_paragraph(f"段落{i}")
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        for i, p in enumerate(chunk["paragraphs"]):
            assert p["paraId"] == i
            assert p["paraIndex"] == i

    def test_format_features_serialized(self, tmp_task_manager):
        """formatFeatures 应完整序列化。"""
        doc = Document()
        p = doc.add_paragraph("测试")
        p.runs[0].font.size = Pt(14)
        p.runs[0].font.bold = True
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        ff = chunk["paragraphs"][0]["formatFeatures"]
        assert ff["fontSize"] == 14.0
        assert ff["bold"] is True
        assert "alignment" in ff
        assert "firstLineIndent" in ff

    def test_runs_serialized(self, tmp_task_manager):
        """runs[] 应完整序列化每个 RunDetail。"""
        doc = Document()
        p = doc.add_paragraph("Hello")
        run = p.add_run(" World")
        run.font.bold = True
        run.font.size = Pt(12)
        tid = tmp_task_manager.create_task("/t.docx")
        parse_structure(doc, tid, "rule", tmp_task_manager)

        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        runs = chunk["paragraphs"][0]["runs"]
        assert len(runs) == 2
        assert runs[0]["text"] == "Hello"
        assert runs[1]["text"] == " World"
        assert runs[1]["bold"] is True
        assert runs[1]["fontSize"] == 12.0
        # 验证 RunDetail 的所有字段都存在
        for key in ("text", "bold", "italic", "underline", "fontSize",
                     "fontNameChinese", "fontNameWestern", "color",
                     "superscript", "subscript"):
            assert key in runs[0], f"runs[0] 缺少字段: {key}"
