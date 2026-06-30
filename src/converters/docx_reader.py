"""python-docx 封装 — v3.1 完整数据结构。"""
from __future__ import annotations
from dataclasses import dataclass, field
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn


@dataclass
class RunDetail:
    """单个文本运行（run）的格式详情。"""
    text: str = ""
    bold: bool = False
    italic: bool = False
    underline: bool = False
    fontSize: float | None = None
    fontNameChinese: str = ""
    fontNameWestern: str = ""
    color: str | None = None
    superscript: bool = False
    subscript: bool = False


@dataclass
class FormatFeatures:
    """段落级别的格式特征。"""
    fontSize: float | None = None
    bold: bool = False
    alignment: str = "left"
    firstLineIndent: float = 0.0
    spaceBefore: float = 0.0
    spaceAfter: float = 0.0


@dataclass
class ParaData:
    """v3.1 段落数据结构，匹配 paragraphs.json 输出。"""
    paraId: int
    paraIndex: int
    text: str
    styleNameRaw: str = ""
    resolvedType: str = "body"
    resolvedLevel: int = 0
    confidence: float = 0.0
    isAmbiguous: bool = False
    resolvedByLLM: bool = False
    llmReasoning: str | None = None
    formatFeatures: FormatFeatures = field(default_factory=FormatFeatures)
    runs: list[RunDetail] = field(default_factory=list)


_ALIGN_MAP = {
    WD_ALIGN_PARAGRAPH.LEFT: "left",
    WD_ALIGN_PARAGRAPH.CENTER: "center",
    WD_ALIGN_PARAGRAPH.RIGHT: "right",
    WD_ALIGN_PARAGRAPH.JUSTIFY: "justify",
}


def read_docx(path: str) -> Document:
    """读取 .docx 文件，返回 Document 对象。"""
    return Document(path)


def extract_paragraphs(doc: Document) -> list[ParaData]:
    """从 Document 提取所有段落，返回 v3.1 ParaData 列表。

    跳过不含文本且不含图片的空段落。
    """
    result = []
    idx = 0
    para_id = 0
    for para in doc.paragraphs:
        text = para.text
        if not text and not _has_image(para):
            continue
        runs = [extract_run_detail(r) for r in para.runs] if para.runs else []
        ff = extract_format_features(para)
        pd = ParaData(
            paraId=para_id,
            paraIndex=idx,
            text=text,
            styleNameRaw=para.style.name if para.style else "",
            formatFeatures=ff,
            runs=runs,
        )
        result.append(pd)
        para_id += 1
        idx += 1
    return result


def extract_run_detail(run) -> RunDetail:
    """从 python-docx Run 对象提取 RunDetail。

    提取属性：text, bold, italic, underline, fontSize,
    fontNameChinese, fontNameWestern, color, superscript, subscript。
    """
    rd = RunDetail(text=run.text or "")
    if run.font.size:
        rd.fontSize = run.font.size.pt
    rd.bold = bool(run.font.bold)
    rd.italic = bool(run.font.italic)
    rd.underline = bool(run.font.underline)
    # 颜色
    if run.font.color and run.font.color.rgb:
        rd.color = str(run.font.color.rgb)
    # 字体名称（中文 / 西文）从 rPr XML 元素提取
    rPr = run._element.rPr
    if rPr is not None:
        fe = rPr.find(qn("w:rFonts"))
        if fe is not None:
            rd.fontNameWestern = fe.get(qn("w:ascii"), "") or fe.get(qn("w:hAnsi"), "")
            rd.fontNameChinese = fe.get(qn("w:eastAsia"), "") or fe.get(qn("w:hAnsi"), "")
        va = rPr.find(qn("w:vertAlign"))
        if va is not None:
            v = va.get(qn("w:val"))
            if v == "superscript":
                rd.superscript = True
            elif v == "subscript":
                rd.subscript = True
    return rd


def extract_format_features(para) -> FormatFeatures:
    """从 python-docx Paragraph 对象提取 FormatFeatures。

    提取：fontSize（首 run）, bold（首 run）, alignment,
    firstLineIndent, spaceBefore, spaceAfter。
    """
    ff = FormatFeatures()
    ff.alignment = _ALIGN_MAP.get(para.alignment, "left")
    pf = para.paragraph_format
    try:
        if pf.first_line_indent:
            ff.firstLineIndent = pf.first_line_indent.pt * 20 / 360
    except Exception:
        pass
    try:
        if pf.space_before:
            ff.spaceBefore = pf.space_before.pt
    except Exception:
        pass
    try:
        if pf.space_after:
            ff.spaceAfter = pf.space_after.pt
    except Exception:
        pass
    if para.runs:
        r = para.runs[0]
        if r.font.size:
            ff.fontSize = r.font.size.pt
        ff.bold = bool(r.font.bold)
    return ff


def save_docx(doc: Document, path: str) -> None:
    """保存 Document 到指定路径。"""
    doc.save(path)


def _has_image(para) -> bool:
    """检测段落是否包含内联图片（drawing 元素）。"""
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    return len(para._element.findall(f"{{{ns}}}r/{{{ns}}}drawing")) > 0
