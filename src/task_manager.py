"""任务状态管理。"""
from __future__ import annotations
import json, os, shutil, uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

class TaskManager:
    CHUNK_SIZE = 500

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = Path(base_dir or "/tmp/layout_tasks")
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def create_task(self, source_path: str) -> str:
        task_id = str(uuid.uuid4())
        work_dir = self._task_dir(task_id)
        work_dir.mkdir(parents=True, exist_ok=True)
        (work_dir / "structure").mkdir(exist_ok=True)
        (work_dir / "exports").mkdir(exist_ok=True)   # v3.1 预留
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        exp = (datetime.now(timezone.utc) + timedelta(days=7)).isoformat(timespec="seconds")
        self._write_meta(task_id, {"taskId": task_id, "status": "created", "sourcePath": source_path, "createdAt": now, "updatedAt": now, "expiresAt": exp})
        return task_id

    def get_task_dir(self, task_id: str) -> Path:
        return self._task_dir(task_id)

    def get_meta(self, task_id: str) -> dict:
        return json.loads((self._task_dir(task_id) / "meta.json").read_text(encoding="utf-8"))

    def update_meta(self, task_id: str, **kwargs: Any) -> None:
        meta = self.get_meta(task_id)
        meta.update(kwargs)
        meta["updatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self._write_meta(task_id, meta)

    def task_exists(self, task_id: str) -> bool:
        return (self._task_dir(task_id) / "meta.json").exists()

    def save_json(self, task_id: str, filename: str, data: Any) -> None:
        path = self._safe_path(task_id, filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def load_json(self, task_id: str, filename: str) -> Any:
        path = self._safe_path(task_id, filename)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None

    def save_paragraph_chunk(self, task_id: str, page_index: int, data: dict) -> None:
        self.save_json(task_id, f"structure/paragraphs_p{page_index:04d}.json", data)

    def load_paragraph_chunk(self, task_id: str, page_index: int) -> dict | None:
        return self.load_json(task_id, f"structure/paragraphs_p{page_index:04d}.json")

    def cleanup_expired(self, max_age_hours: int = 168) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        removed = 0
        for td in self.base_dir.iterdir():
            if not td.is_dir(): continue
            mp = td / "meta.json"
            if not mp.exists(): continue
            try:
                meta = json.loads(mp.read_text(encoding="utf-8"))
                if datetime.fromisoformat(meta["createdAt"]) < cutoff:
                    shutil.rmtree(td); removed += 1
            except (json.JSONDecodeError, KeyError, ValueError): continue
        return removed

    def _task_dir(self, task_id: str) -> Path:
        if not task_id or '..' in task_id or '/' in task_id or '\\' in task_id:
            raise ValueError("Invalid task_id")
        resolved = (self.base_dir / f"layout_task_{task_id}").resolve()
        if not str(resolved).startswith(str(self.base_dir.resolve())):
            raise ValueError("Path traversal detected")
        return resolved

    def _safe_path(self, task_id: str, filename: str) -> Path:
        task_dir = self._task_dir(task_id).resolve()
        target = (task_dir / filename).resolve()
        if not str(target).startswith(str(task_dir) + os.sep):
            raise ValueError("Path traversal detected")
        return target

    def _write_meta(self, task_id: str, meta: dict) -> None:
        (self._task_dir(task_id) / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
