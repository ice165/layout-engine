import json
from pathlib import Path
import pytest
from src.task_manager import TaskManager

class TestTaskManager:
    @pytest.fixture
    def tm(self, tmp_path: Path) -> TaskManager:
        return TaskManager(base_dir=tmp_path)

    def test_create_task_returns_uuid(self, tm):
        assert len(tm.create_task("/f.docx")) == 36

    def test_create_task_creates_exports_dir(self, tm):
        """v3.1: exports/ 子目录必须预留。"""
        tid = tm.create_task("/f.docx")
        assert (tm.get_task_dir(tid) / "exports").is_dir()

    def test_create_task_creates_structure_dir(self, tm):
        tid = tm.create_task("/f.docx")
        assert (tm.get_task_dir(tid) / "structure").is_dir()

    def test_meta_read_write(self, tm):
        tid = tm.create_task("/f.docx")
        meta = tm.get_meta(tid)
        assert meta["status"] == "created"
        tm.update_meta(tid, status="converting")
        assert tm.get_meta(tid)["status"] == "converting"

    def test_save_load_json(self, tm):
        tid = tm.create_task("/f.docx")
        tm.save_json(tid, "test.json", {"k": "v"})
        assert tm.load_json(tid, "test.json") == {"k": "v"}

    def test_paragraph_chunk(self, tm):
        tid = tm.create_task("/f.docx")
        data = {"version": "1.0", "totalCount": 10, "shardIndex": 0, "shardTotal": 1, "paragraphs": []}
        tm.save_paragraph_chunk(tid, 0, data)
        loaded = tm.load_paragraph_chunk(tid, 0)
        assert loaded == data

    def test_task_exists(self, tm):
        tid = tm.create_task("/f.docx")
        assert tm.task_exists(tid) is True
        assert tm.task_exists("bad") is False

    def test_cleanup_expired(self, tm):
        tid = tm.create_task("/f.docx")
        meta_path = tm.get_task_dir(tid) / "meta.json"
        old = tm.get_meta(tid)
        old["createdAt"] = "2020-01-01T00:00:00Z"
        meta_path.write_text(json.dumps(old, ensure_ascii=False))
        removed = tm.cleanup_expired(max_age_hours=168)
        assert removed == 1
        assert not tm.task_exists(tid)
