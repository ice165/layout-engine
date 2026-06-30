"""E2E 测试共享 Fixtures。

提供三种测试文档的 docx 构建函数和共用样式配置。
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from docx import Document
from docx.shared import Pt


# ---------------------------------------------------------------------------
# 共用样式配置
# ---------------------------------------------------------------------------
STYLE_CONFIG = {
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


# ---------------------------------------------------------------------------
# 文档 Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def thesis_docx() -> Path:
    """标准论文格式文档：Heading 1/2/3 + Normal 样式。

    章节结构：
      - 第一章 绪论 (Heading 1)
        - 1.1 研究背景 (Heading 2)
        - 正文段落
        - 1.2 研究目的 (Heading 2)
        - 正文段落
        - 1.3 论文结构 (Heading 2)
        - 正文段落
    """
    doc = Document()
    doc.add_paragraph("第一章 绪论", style="Heading 1")
    doc.add_paragraph("1.1 研究背景", style="Heading 2")
    doc.add_paragraph(
        "随着信息技术的快速发展，文档自动化排版成为重要的研究课题。"
        "传统的手动排版方式不仅效率低下，而且难以保证格式一致性。"
    )
    doc.add_paragraph("1.2 研究目的", style="Heading 2")
    doc.add_paragraph(
        "本研究旨在开发一套智能文档排版系统，能够自动识别文档结构，"
        "统一应用样式规范，生成高质量的排版结果。"
    )
    doc.add_paragraph("1.3 论文结构", style="Heading 2")
    doc.add_paragraph(
        "本论文共分为五章。第二章介绍相关技术背景，"
        "第三章阐述系统设计方案，第四章展示实验结果，"
        "第五章总结全文并展望未来工作。"
    )

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        doc.save(f.name)
    path = Path(f.name)
    yield path
    path.unlink(missing_ok=True)


@pytest.fixture
def manual_docx() -> Path:
    """手动格式文档：通过字体字号模拟标题，不使用 Word 命名样式。

    典型场景：
      - 用户用手动加粗+大字号的 Normal 段落充当标题
      - 无 Heading 样式，但文本本身含编号模式
    """
    doc = Document()

    # 模拟"标题"：手动加大字号 + 加粗
    title1 = doc.add_paragraph("第一章 手动标题")
    title1.runs[0].font.size = Pt(16)
    title1.runs[0].bold = True

    doc.add_paragraph("这是第一章下的正文内容，用于测试手动格式文档的处理能力。")

    # L2 标题
    title2 = doc.add_paragraph("1.1 第一节")
    title2.runs[0].font.size = Pt(14)
    title2.runs[0].bold = True

    doc.add_paragraph("第一节正文内容。")

    # 另一个 L2
    title3 = doc.add_paragraph("1.2 第二节")
    title3.runs[0].font.size = Pt(14)
    title3.runs[0].bold = True

    doc.add_paragraph("第二节正文内容。")

    # 手动空格缩进的段落
    indent_para = doc.add_paragraph("  这是一段使用空格手动缩进的正文。")
    indent_para.runs[0].font.size = Pt(12)

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        doc.save(f.name)
    path = Path(f.name)
    yield path
    path.unlink(missing_ok=True)


@pytest.fixture
def bare_docx() -> Path:
    """无编号裸文档：纯正文段落，无任何标题样式或编号模式。

    这是最难的场景——既没有 Word 样式，也没有可识别的编号模式，
    structure_parser 应标记为 ambiguous。
    """
    doc = Document()
    for i in range(6):
        doc.add_paragraph(
            f"这是第{i + 1}段正文内容，没有任何标题样式，也没有任何编号模式。"
            "所有段落都是纯文本格式，需要依赖更高级的分析手段来确定结构。"
        )

    with tempfile.NamedTemporaryFile(suffix=".docx", delete=False) as f:
        doc.save(f.name)
    path = Path(f.name)
    yield path
    path.unlink(missing_ok=True)
