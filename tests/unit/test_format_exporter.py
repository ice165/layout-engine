"""format_exporter 模块测试。"""
from pathlib import Path

import pytest
from docx import Document

from src.exporter.format_exporter import export_to_docx, export_to_pdf


class TestFormatExporter:
    """测试 DOCX 导出和 PDF 占位方法。"""

    def test_export_to_docx_saves_file(self, tmp_path: Path) -> None:
        """export_to_docx 将 Document 保存为指定路径的 .docx 文件。"""
        doc = Document()
        doc.add_paragraph("Hello, world!")

        output_path = tmp_path / "output.docx"
        export_to_docx(doc, str(output_path))

        assert output_path.exists()
        assert output_path.stat().st_size > 0

    def test_export_to_docx_creates_parent_dirs(self, tmp_path: Path) -> None:
        """当父目录不存在时自动创建。"""
        doc = Document()
        doc.add_paragraph("Test")

        output_path = tmp_path / "nested" / "dir" / "output.docx"
        export_to_docx(doc, str(output_path))

        assert output_path.exists()

    def test_export_to_pdf_raises_not_implemented(self, tmp_path: Path) -> None:
        """export_to_pdf 在 Phase 2 实现之前抛出 NotImplementedError。"""
        doc = Document()
        output_path = tmp_path / "output.pdf"

        with pytest.raises(NotImplementedError, match="Phase 2"):
            export_to_pdf(doc, str(output_path))
