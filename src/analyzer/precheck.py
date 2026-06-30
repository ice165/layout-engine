"""预检评分 — v3.1（含 mathFormulaCount + estimatedLatexFidelity）。"""
from __future__ import annotations
import re
from collections import Counter
from typing import Any
from docx import Document
from docx.oxml.ns import qn

DEFAULT_THRESHOLDS = {"ruleMin": 80, "hybridMin": 55}
HEADING_STYLES = (
    {f"Heading {i}" for i in range(1, 7)}
    | {f"标题 {i}" for i in range(1, 7)}
    | {f"标题{i}" for i in range(1, 7)}
)


def run_precheck(doc: Document, thresholds: dict | None = None) -> dict:
    """执行四维预检评分，返回总分、推荐模式、各维度分数、风险列表和基础统计。"""
    t = thresholds or DEFAULT_THRESHOLDS
    dims = {
        "styleStandardization": score_style_standardization(doc),
        "structureRegularity": score_structure_regularity(doc),
        "formatConsistency": score_format_consistency(doc),
        "elementCompatibility": score_element_compatibility(doc),
    }
    total = sum(dims.values())
    if total >= t["ruleMin"]:
        mode = "rule"
    elif total >= t["hybridMin"]:
        mode = "hybrid"
    else:
        mode = "llm"
    stats = compute_basic_stats(doc)
    return {
        "totalScore": total,
        "recommendedMode": mode,
        "dimensionScores": dims,
        "riskList": detect_risks(doc),
        "basicStats": stats,
    }


def score_style_standardization(doc: Document) -> int:
    """样式标准化评分 (0-40)：命名样式使用率越高，得分越高。"""
    total = len(doc.paragraphs) or 1
    named = sum(
        1
        for p in doc.paragraphs
        if (p.style.name if p.style else "") in HEADING_STYLES
        or (p.style.name if p.style else "").startswith("Heading")
        or (p.style.name if p.style else "") not in ("", "Normal")
    )
    return min(40, int(named / total * 40))


def score_structure_regularity(doc: Document) -> int:
    """结构规整度评分 (0-25)：编号模式的一致性越高，得分越高。"""
    patterns = []
    for p in doc.paragraphs:
        m = re.match(
            r"^(?:第[一二三四五六七八九十\d]+章|[一二三四五六七八九十]+[、．.]|\d+(?:\.\d+)*[.、\s]|[（(]\d+[)）])",
            p.text.strip(),
        )
        if m:
            patterns.append(m.group())
    if len(patterns) < 2:
        return 10
    c = Counter(patterns)
    return min(25, int(10 + c.most_common(1)[0][1] / len(patterns) * 15))


def score_format_consistency(doc: Document) -> int:
    """格式一致性评分 (0-20)：字号变异系数越小，得分越高。"""
    sizes = []
    for p in doc.paragraphs:
        for r in p.runs:
            if r.font.size:
                sizes.append(r.font.size.pt)
    if len(sizes) < 2:
        return 20
    avg = sum(sizes) / len(sizes)
    cv = (sum((s - avg) ** 2 for s in sizes) / len(sizes)) ** 0.5 / avg if avg else 1.0
    return max(0, min(20, int(20 * (1 - cv))))


def score_element_compatibility(doc: Document) -> int:
    """元素兼容性评分 (0-15)：浮动图片越多，扣分越多。"""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    total = len(doc.paragraphs) or 1
    problems = 0
    for p in doc.paragraphs:
        for d in p._element.findall(f".//{{{ns}}}drawing"):
            if d.find(f".//{qn('wp:anchor')}") is not None:
                problems += 1
    return max(0, min(15, 15 - int(problems / total * 100)))


def detect_risks(doc: Document) -> list[dict]:
    """检测排版风险项。"""
    risks = []
    manual = sum(
        1 for p in doc.paragraphs if (p.text or "").startswith(("  ", "　"))
    )
    if manual:
        risks.append(
            {
                "level": 1,
                "category": "format",
                "description": f"{manual}处手动空格缩进",
                "autoFixable": True,
                "requiresLevel3": False,
            }
        )
    return risks


def compute_basic_stats(doc: Document) -> dict:
    """计算文档基础统计信息（v3.1 含 mathFormulaCount 和 estimatedLatexFidelity）。"""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    heading = sum(
        1
        for p in doc.paragraphs
        if (p.style.name if p.style else "") in HEADING_STYLES
    )

    total_img = sum(
        len(p._element.findall(f".//{{{ns}}}drawing")) for p in doc.paragraphs
    )
    floating = 0
    for p in doc.paragraphs:
        for d in p._element.findall(f".//{{{ns}}}drawing"):
            if d.find(f".//{qn('wp:anchor')}") is not None:
                floating += 1

    # v3.1: 数学公式计数（OMML 对象检测）
    math_count = 0
    for p in doc.paragraphs:
        math_count += len(p._element.findall(f".//{{{ns}}}oMath"))
        math_count += len(p._element.findall(f".//{{{ns}}}oMathPara"))

    # 脚注计数
    footnote_count = 0
    try:
        fp = doc.part.element.find(f".//{{{ns}}}footnotes")
        if fp is not None:
            footnote_count = max(0, len(fp.findall(f"{{{ns}}}footnote")) - 1)
    except Exception:
        pass

    # v3.1: LaTeX 保真度预估
    if math_count == 0:
        fidelity = "high"
    elif math_count <= 5:
        fidelity = "medium"
    else:
        fidelity = "low"

    return {
        "totalParagraphs": len([p for p in doc.paragraphs if p.text.strip()]),
        "headingCount": heading,
        "tableCount": len(doc.tables),
        "imageCount": total_img,
        "floatingImageCount": floating,
        "textBoxCount": 0,
        "footnoteCount": footnote_count,
        "mathFormulaCount": math_count,
        "estimatedLatexFidelity": fidelity,
    }
