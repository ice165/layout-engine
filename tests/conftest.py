from pathlib import Path
import pytest
from src.task_manager import TaskManager

@pytest.fixture
def tmp_task_manager(tmp_path: Path) -> TaskManager:
    return TaskManager(base_dir=tmp_path)
