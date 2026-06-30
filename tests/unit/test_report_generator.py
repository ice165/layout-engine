"""report_generator 模块测试。"""
from pathlib import Path

import pytest

from src.task_manager import TaskManager
from src.report.report_generator import generate_report


class TestReportGenerator:
    """测试报告生成功能。"""

    def _populate_task(self, tm: TaskManager, task_id: str) -> None:
        """向任务目录写入模拟中间产物。"""
        # meta.json 已由 create_task 创建
        tm.update_meta(task_id, status="completed")

        # 写入结构化段落
        chunk = {
            "version": "1.0",
            "taskId": task_id,
            "totalCount": 2,
            "shardIndex": 0,
            "shardTotal": 1,
            "paragraphs": [
                {
                    "paraId": 0,
                    "paraIndex": 0,
                    "text": "第一章 概述",
                    "styleNameRaw": "Heading 1",
                    "resolvedType": "heading",
                    "resolvedLevel": 1,
                    "confidence": 0.95,
                    "isAmbiguous": False,
                    "resolvedByLLM": False,
                    "llmReasoning": None,
                    "formatFeatures": {
                        "fontSize": 16.0,
                        "bold": True,
                        "alignment": "left",
                        "firstLineIndent": 0.0,
                        "spaceBefore": 0.0,
                        "spaceAfter": 0.0,
                    },
                    "runs": [
                        {
                            "text": "第一章 概述",
                            "bold": True,
                            "italic": False,
                            "underline": False,
                            "fontSize": 16.0,
                            "fontNameChinese": "黑体",
                            "fontNameWestern": "",
                            "color": None,
                            "superscript": False,
                            "subscript": False,
                        }
                    ],
                },
                {
                    "paraId": 1,
                    "paraIndex": 1,
                    "text": "这是一段正文。",
                    "styleNameRaw": "Normal",
                    "resolvedType": "body",
                    "resolvedLevel": 0,
                    "confidence": 0.98,
                    "isAmbiguous": False,
                    "resolvedByLLM": False,
                    "llmReasoning": None,
                    "formatFeatures": {
                        "fontSize": 12.0,
                        "bold": False,
                        "alignment": "left",
                        "firstLineIndent": 0.0,
                        "spaceBefore": 0.0,
                        "spaceAfter": 0.0,
                    },
                    "runs": [
                        {
                            "text": "这是一段正文。",
                            "bold": False,
                            "italic": False,
                            "underline": False,
                            "fontSize": 12.0,
                            "fontNameChinese": "宋体",
                            "fontNameWestern": "",
                            "color": None,
                            "superscript": False,
                            "subscript": False,
                        }
                    ],
                },
            ],
        }
        tm.save_paragraph_chunk(task_id, 0, chunk)

        # 写入预检结果
        tm.save_json(task_id, "precheck_result.json", {
            "totalScore": 90,
            "recommendedMode": "rule",
            "basicStats": {
                "totalParagraphs": 2,
                "headingCount": 1,
                "tableCount": 0,
                "imageCount": 0,
            },
        })

    def test_generate_report_md_creates_file(
        self, tmp_task_manager: TaskManager
    ) -> None:
        """generate_report(format='md') 在 exports/ 下创建 .md 文件。"""
        task_id = tmp_task_manager.create_task("/test.docx")
        self._populate_task(tmp_task_manager, task_id)

        report_path = generate_report(task_id, tmp_task_manager, "md")

        assert report_path.exists()
        assert report_path.suffix == ".md"

    def test_generate_report_txt_creates_file(
        self, tmp_task_manager: TaskManager
    ) -> None:
        """generate_report(format='txt') 在 exports/ 下创建 .txt 文件。"""
        task_id = tmp_task_manager.create_task("/test.docx")
        self._populate_task(tmp_task_manager, task_id)

        report_path = generate_report(task_id, tmp_task_manager, "txt")

        assert report_path.exists()
        assert report_path.suffix == ".txt"

    def test_generate_report_contains_task_id(
        self, tmp_task_manager: TaskManager
    ) -> None:
        """报告内容包含 taskId。"""
        task_id = tmp_task_manager.create_task("/test.docx")
        self._populate_task(tmp_task_manager, task_id)

        report_path = generate_report(task_id, tmp_task_manager, "md")
        content = report_path.read_text(encoding="utf-8")

        assert task_id in content

    def test_generate_report_contains_stats(
        self, tmp_task_manager: TaskManager
    ) -> None:
        """报告内容包含段落统计信息。"""
        task_id = tmp_task_manager.create_task("/test.docx")
        self._populate_task(tmp_task_manager, task_id)

        report_path = generate_report(task_id, tmp_task_manager, "md")
        content = report_path.read_text(encoding="utf-8")

        assert "2" in content  # totalCount
        assert "1" in content  # headingCount

    def test_generate_report_for_missing_task(
        self, tmp_task_manager: TaskManager
    ) -> None:
        """对不存在的 task_id 抛出 FileNotFoundError。"""
        with pytest.raises(FileNotFoundError, match="TASK_NOT_FOUND"):
            generate_report("nonexistent-id", tmp_task_manager, "md")
