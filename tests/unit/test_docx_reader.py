"""测试 docx_reader — v3.1 数据结构（RunDetail, FormatFeatures, ParaData, runs[]）。"""
from docx import Document
from docx.shared import Pt
import pytest
from src.converters.docx_reader import (
    read_docx,
    extract_paragraphs,
    save_docx,
    RunDetail,
    FormatFeatures,
    ParaData,
)


class TestDocxReader:
    def test_extract_includes_runs_array(self):
        """验证 extract_paragraphs 返回完整 runs[] 数组，每个元素为 RunDetail。"""
        doc = Document()
        p = doc.add_paragraph("测试")
        run = p.runs[0]
        run.font.size = Pt(14)
        run.font.bold = True
        items = extract_paragraphs(doc)
        assert len(items) == 1
        assert len(items[0].runs) == 1
        r = items[0].runs[0]
        assert isinstance(r, RunDetail)
        assert r.text == "测试"
        assert r.fontSize == 14.0
        assert r.bold is True

    def test_format_features_extracted(self):
        """验证 extract_paragraphs 提取 formatFeatures。"""
        doc = Document()
        p = doc.add_paragraph("body")
        p.runs[0].font.size = Pt(12)
        items = extract_paragraphs(doc)
        ff = items[0].formatFeatures
        assert ff.alignment == "left"
        assert ff.fontSize == 12.0

    def test_resolved_by_llm_defaults_false(self):
        """验证 resolvedByLLM 默认为 False，llmReasoning 默认为 None。"""
        doc = Document()
        doc.add_paragraph("x")
        items = extract_paragraphs(doc)
        assert items[0].resolvedByLLM is False
        assert items[0].llmReasoning is None

    def test_run_detail_all_fields(self):
        """验证 RunDetail 所有字段默认值。"""
        rd = RunDetail()
        assert rd.text == ""
        assert rd.bold is False
        assert rd.italic is False
        assert rd.underline is False
        assert rd.fontSize is None
        assert rd.fontNameChinese == ""
        assert rd.fontNameWestern == ""
        assert rd.color is None
        assert rd.superscript is False
        assert rd.subscript is False

    def test_italic_and_underline_runs(self):
        """验证斜体和下划线 run 属性提取。"""
        doc = Document()
        p = doc.add_paragraph()
        run = p.add_run("斜体下划线")
        run.font.italic = True
        run.font.underline = True
        run.font.size = Pt(12)
        items = extract_paragraphs(doc)
        r = items[0].runs[0]
        assert r.italic is True
        assert r.underline is True
        assert r.fontSize == 12.0

    def test_multiple_runs(self):
        """验证多个 run 的段落正确提取全部 runs。"""
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("Hello ").font.size = Pt(12)
        p.add_run("World").font.bold = True
        items = extract_paragraphs(doc)
        assert len(items[0].runs) == 2
        assert items[0].runs[0].text == "Hello "
        assert items[0].runs[1].text == "World"
        assert items[0].runs[1].bold is True
        # 段落文本合并
        assert items[0].text == "Hello World"

    def test_paragraph_with_image_not_skipped(self):
        """验证含图片的段落不会被跳过（_has_image 返回 True 时保留）。"""
        doc = Document()
        p = doc.add_paragraph("图文")
        # 手动注入 drawing 元素模拟图片段落
        from lxml import etree
        nsmap = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                 "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"}
        drawing = etree.SubElement(p._element, f"{{{nsmap['w']}}}r")
        etree.SubElement(drawing, f"{{{nsmap['w']}}}drawing")
        items = extract_paragraphs(doc)
        assert len(items) == 1

    def test_read_and_save_docx(self, tmp_path):
        """验证 read_docx + save_docx 往返。"""
        doc = Document()
        doc.add_paragraph("保存测试")
        save_path = tmp_path / "test_output.docx"
        save_docx(doc, str(save_path))
        assert save_path.exists()
        doc2 = read_docx(str(save_path))
        items = extract_paragraphs(doc2)
        assert len(items) == 1
        assert items[0].text == "保存测试"

    def test_format_features_font_size_from_first_run(self):
        """验证 FormatFeatures.fontSize 取自第一个 run 的字号。"""
        doc = Document()
        p = doc.add_paragraph()
        p.add_run("大字").font.size = Pt(18)
        p.add_run("小字").font.size = Pt(8)
        items = extract_paragraphs(doc)
        assert items[0].formatFeatures.fontSize == 18.0
        assert items[0].formatFeatures.bold is False

    def test_format_features_alignment_center(self):
        """验证居中对齐提取。"""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        doc = Document()
        p = doc.add_paragraph("居中")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        items = extract_paragraphs(doc)
        assert items[0].formatFeatures.alignment == "center"

    def test_format_features_alignment_right(self):
        """验证右对齐提取。"""
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        doc = Document()
        p = doc.add_paragraph("靠右")
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        items = extract_paragraphs(doc)
        assert items[0].formatFeatures.alignment == "right"

    def test_para_data_defaults(self):
        """验证 ParaData 默认值正确。"""
        pd = ParaData(paraId=0, paraIndex=0, text="test")
        assert pd.styleNameRaw == ""
        assert pd.resolvedType == "body"
        assert pd.resolvedLevel == 0
        assert pd.confidence == 0.0
        assert pd.isAmbiguous is False
        assert pd.resolvedByLLM is False
        assert pd.llmReasoning is None
        assert isinstance(pd.formatFeatures, FormatFeatures)
        assert pd.runs == []

    def test_empty_paragraphs_skipped(self):
        """验证纯空段落被跳过。"""
        doc = Document()
        doc.add_paragraph("")  # 空段落
        doc.add_paragraph("有效")
        items = extract_paragraphs(doc)
        assert len(items) == 1
        assert items[0].text == "有效"

    def test_paragraph_index_sequential(self):
        """验证 paraIndex 连续递增。"""
        doc = Document()
        doc.add_paragraph("A")
        doc.add_paragraph("B")
        doc.add_paragraph("C")
        items = extract_paragraphs(doc)
        assert [p.paraIndex for p in items] == [0, 1, 2]
        assert [p.paraId for p in items] == [0, 1, 2]
