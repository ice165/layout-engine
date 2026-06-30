# Layout MCP Server

多格式文档智能统一排版系统 MCP Server -- 通过 MCP 协议提供文档格式转换、结构解析、排版统一与导出一体化服务。

## 快速开始

**环境要求：** Python >= 3.10

```bash
# 安装依赖
poetry install

# 运行 MCP Server
poetry run python -m src.mcp_server
```

## MCP 配置

在 MCP 客户端配置文件中添加：

```json
{
  "mcpServers": {
    "layout-mcp": {
      "command": "poetry",
      "args": ["run", "python", "-m", "src.mcp_server"]
    }
  }
}
```

## 工具列表

| 序号 | 工具名称                   | 功能描述                       |
|------|---------------------------|-------------------------------|
| 1    | `convert_document_to_docx` | 格式转换 + 懒任务创建（MVP: docx 仅支持） |
| 2    | `precheck_document_layout` | 预检评分 + 风险检测              |
| 3    | `parse_document_structure` | 结构解析（强制 rule 模式）        |
| 4    | `apply_document_layout`    | L1+L2 排版 + headingFallback   |
| 5    | `export_document_to_format` | docx 导出（pdf/latex/html 为 Phase 2/3） |
| 6    | `query_task_status`        | 任务状态 + 产物路径查询           |

## 测试

```bash
# 运行全部测试
poetry run pytest

# 带覆盖率报告
poetry run pytest --cov=src --cov-report=term -v

# 仅单元测试
poetry run pytest tests/unit -v

# 仅集成测试
poetry run pytest tests/integration -v

# 仅 E2E 测试
poetry run pytest tests/e2e -v
```

## 项目结构

```
Project4/
├── pyproject.toml              # 项目配置与依赖
├── README.md                   # 本文件
├── src/
│   ├── __init__.py
│   ├── mcp_server.py           # FastMCP 入口 — 6 个 MCP 工具
│   ├── task_manager.py         # 任务生命周期管理
│   ├── error_codes.py          # 统一错误码枚举
│   ├── analyzer/
│   │   ├── __init__.py
│   │   ├── precheck.py         # 预检评分引擎（四维评分）
│   │   └── structure_parser.py # 结构解析（双层标题识别）
│   ├── converters/
│   │   ├── __init__.py
│   │   └── docx_reader.py      # python-docx 封装（读写）
│   ├── exporter/
│   │   ├── __init__.py
│   │   └── format_exporter.py  # 格式导出（docx / pdf / latex / html）
│   ├── layout/
│   │   ├── __init__.py
│   │   └── style_applier.py    # L1+L2 排版操作 + headingFallback
│   └── report/
│       ├── __init__.py
│       └── report_generator.py # 排版报告生成
├── tests/
│   ├── __init__.py
│   ├── conftest.py             # 共享 fixtures
│   ├── unit/                   # 单元测试
│   ├── integration/            # 集成测试（MCP 工具）
│   └── e2e/                    # E2E 全链路测试
│       └── samples/            # 测试用文档样本
├── docs/
│   └── superpowers/
│       ├── specs/              # 设计规格文档
│       └── plans/              # 实现计划文档
└── .superpowers/
    └── sdd/                    # 任务执行报告
```
