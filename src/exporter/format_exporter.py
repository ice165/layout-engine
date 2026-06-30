"""格式导出 — DOCX 保存与 PDF 占位（Phase 2）。"""
from __future__ import annotations

from pathlib import Path

from docx import Document


def export_to_docx(
    doc: Document, path: str | Path, update_fields: bool = True
) -> None:
    """将 Document 保存为 .docx 文件。

    自动创建不存在的父目录。update_fields 保留供未来扩展。
    """
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(output))


def export_to_pdf(doc: Document, path: str | Path) -> None:
    """导出为 PDF（Phase 2 实现）。"""
    raise NotImplementedError(
        "PDF 导出将在 Phase 2 中实现。当前 MVP 仅支持 .docx 格式。"
    )
