# Task 2 执行报告: TaskManager

**时间:** 2026-06-30
**状态:** 已完成
**分支:** master (commit 7b9a977)

## 执行摘要

实现 `src/task_manager.py`，包含任务生命周期管理的核心类 `TaskManager`。

## 文件变更

| 文件 | 操作 | 行数 |
|------|------|------|
| `src/task_manager.py` | 新建 | 75 |
| `tests/unit/test_task_manager.py` | 新建 | 55 |
| `tests/conftest.py` | 新建 | 6 |

## 测试结果

```
tests/unit/test_task_manager.py::TestTaskManager::test_create_task_returns_uuid PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_create_task_creates_exports_dir PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_create_task_creates_structure_dir PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_meta_read_write PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_save_load_json PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_paragraph_chunk PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_task_exists PASSED
tests/unit/test_task_manager.py::TestTaskManager::test_cleanup_expired PASSED

8 passed in 0.09s
```

## v3.1 关键功能

- `create_task` 创建 `exports/` 子目录（v3.1 新增）
- `create_task` 创建 `structure/` 子目录
- `save_paragraph_chunk` / `load_paragraph_chunk` 分片存储（自动命名 `structure/paragraphs_p{page_index:04d}.json`）
- `CHUNK_SIZE = 500` 常量定义
- 7 天自动过期机制

## 实现的方法

| 方法 | 说明 |
|------|------|
| `create_task(source_path)` | 创建任务，返回 UUID |
| `get_task_dir(task_id)` | 返回任务工作目录 |
| `get_meta(task_id)` | 读取 meta.json |
| `update_meta(task_id, **kwargs)` | 更新 meta.json 字段 |
| `task_exists(task_id)` | 检查任务是否存在 |
| `save_json(task_id, filename, data)` | 保存 JSON 文件 |
| `load_json(task_id, filename)` | 读取 JSON 文件 |
| `save_paragraph_chunk(task_id, page_index, data)` | 保存段落分片 |
| `load_paragraph_chunk(task_id, page_index)` | 读取段落分片 |
| `cleanup_expired(max_age_hours)` | 清理过期任务 |

## 关注事项

- 无。所有 8 个测试均已通过。
