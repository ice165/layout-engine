"""precheck 预检评分引擎 — v3.1 测试（含 mathFormulaCount + estimatedLatexFidelity）。"""
from docx import Document
from src.analyzer.precheck import run_precheck, score_style_standardization


class TestPrecheck:
    def test_returns_math_count(self):
        """验证 basicStats 包含 v3.1 新增的 mathFormulaCount 和 estimatedLatexFidelity 字段。"""
        doc = Document()
        doc.add_paragraph("test", style="Normal")
        r = run_precheck(doc)
        assert "mathFormulaCount" in r["basicStats"]
        assert "estimatedLatexFidelity" in r["basicStats"]

    def test_zero_formula_is_high_fidelity(self):
        """零数学公式时 estimatedLatexFidelity 应为 'high'。"""
        doc = Document()
        doc.add_paragraph("test")
        r = run_precheck(doc)
        assert r["basicStats"]["estimatedLatexFidelity"] == "high"

    def test_named_style_scores_high(self):
        """命名样式占比 >= 75% 时应获得 >= 30 的标准化分数。"""
        doc = Document()
        doc.add_paragraph("Ch1", style="Heading 1")
        doc.add_paragraph("Ch2", style="Heading 2")
        doc.add_paragraph("Ch3", style="Heading 3")
        doc.add_paragraph("body", style="Normal")
        s = score_style_standardization(doc)
        assert s >= 30
