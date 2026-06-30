# Task 8 完成报告: mcp_server — 6 个 MCP 工具

**日期:** 2026-06-30  
**提交:** `e3c2482`  
**分支:** master  
**状态:** 完成

---

## 实现概要

创建 `src/mcp_server.py`，使用 `mcp.server.FastMCP` 框架，将 6 个业务模块封装为 MCP 工具。

### 6 个 MCP 工具

| # | 工具名 | 功能 | 依赖模块 |
|---|--------|------|----------|
| 1 | `convert_document_to_docx` | 格式验证 + 懒任务创建（MVP: docx 仅支持） | `docx_reader`, `task_manager` |
| 2 | `precheck_document_layout` | 四维评分 + 风险检测 | `precheck` |
| 3 | `parse_document_structure` | 双层标题识别（强制 rule 模式） | `structure_parser` |
| 4 | `apply_document_layout` | L1+L2 排版 + headingFallback（v3.1） | `style_applier` |
| 5 | `export_document_to_format` | docx 导出（pdf/latex/html → Phase 2/3 错误） | `format_exporter` |
| 6 | `query_task_status` | 任务状态 + 产物路径查询 | `task_manager` |

### 统一错误处理模式

所有工具均使用 try/except 捕获 `LayoutError` 和通用异常：

```python
# 成功响应
{"success": True, "taskId": "...", ...}

# 错误响应
{"success": False, "errorCode": "FILE_NOT_FOUND|TASK_NOT_FOUND|UNSUPPORTED_FORMAT|INTERNAL_ERROR|STYLE_CONFIG_INVALID", "message": "..."}
```

### 工具间数据流

```
convert_document_to_docx → taskId
    ↓
precheck_document_layout(taskId) → precheck_result.json
    ↓
parse_document_structure(taskId) → paragraphs_p0000.json (分片)
    ↓
apply_document_layout(taskId) → layout_output.docx
    ↓
export_document_to_format(taskId, "docx") → exported_output.docx
    ↓
query_task_status(taskId) → 状态 + 产物路径
```

### 关键设计决策

1. **FastMCP from mcp.server** — 项目依赖 `mcp` SDK（非独立 fastmcp 包），FastMCP 已内置在 `mcp.server` 模块中
2. **@mcp.tool() 返回原始函数** — 装饰器返回原函数，可直接在测试中调用，无需 Client 包装
3. **全局 TaskManager** — 模块级单例，可通过 `LAYOUT_TASKS_DIR` 环境变量配置工作目录
4. **默认样式合并** — `apply_document_layout` 接受 JSON 样式配置，与 `DEFAULT_STYLE` 深层合并
5. **Phase 2/3 显式错误** — `export_document_to_format` 对 pdf/latex/html 返回明确的 Phase 2/3 错误消息

---

## 测试结果

### 集成测试（3 个）
`tests/integration/test_mcp_convert.py`:

| 测试 | 结果 |
|------|------|
| `test_success` — 正常 docx 返回 taskId | PASS |
| `test_file_not_found` — 不存在文件返回 FILE_NOT_FOUND | PASS |
| `test_unsupported_format` — 非 docx 返回 UNSUPPORTED_FORMAT | PASS |

### 全量测试
```
84 passed in 1.49s
```

- 81 个单元测试（Tasks 1-7）
- 3 个集成测试（Task 8）
- 0 失败，0 警告

### 错误处理冒烟测试
- `TASK_NOT_FOUND` — 4 个依赖 taskId 的工具全部正确返回
- `UNSUPPORTED_FORMAT` — pdf/latex/html 返回 Phase 2/3 消息，xlsx 返回通用消息
- `FILE_NOT_FOUND` — 缺失文件正确返回

---

## 文件清单

| 文件 | 操作 | 行数 |
|------|------|------|
| `src/mcp_server.py` | 新建 | ~280 |
| `tests/integration/test_mcp_convert.py` | 新建 | ~67 |

---

## 验证清单

- [x] 6 个工具全部注册于 FastMCP 实例
- [x] 所有工具返回统一 `{"success": True/False, ...}` 格式
- [x] LayoutError + 通用异常被正确捕获
- [x] pdf/latex/html 导出返回 Phase 2/3 显式错误
- [x] 集成测试覆盖 3 个核心场景
- [x] 全量 84 个测试通过
- [x] Git 提交完成
