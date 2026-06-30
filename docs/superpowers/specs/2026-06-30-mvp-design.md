# 多格式文档智能统一排版系统 — MVP 设计文档

**日期**: 2026-06-30
**版本**: 2.0
**来源**: 项目计划书 v3.1 + brainstorming 会话确认

---

## 一、核心决策汇总

| # | 决策项 | 选择 |
|---|--------|------|
| 1 | 大模型调用架构 | 方案A：两阶段交互（工具解析 → Claude推理 → resolve写入） |
| 2 | 中间产物序列化 | JSON 分片存储，500段落/片 |
| 3 | 任务创建方式 | 懒创建，convert 不传 taskId 时自动创建 |
| 4 | MCP 框架 | FastMCP (官方 Python SDK) |
| 5 | 测试框架 | pytest + pytest-cov |
| 6 | 依赖管理 | Poetry + pyproject.toml |
| 7 | Python 版本 | ≥ 3.10 |
| 8 | MVP 输入格式 | 仅 .docx |
| 9 | MVP MCP 工具数 | 6 个（含 query_task_status） |
| 10 | Canonical Format | .docx 为唯一内部规范格式，LaTeX/HTML 为 Phase 3 下游产物 |

---

## 二、MVP 架构

```
┌──────────────────────────────────────────────────┐
│              Claude Code (MCP Client)             │
│         自然语言理解 · 流程编排 · 样式配置          │
├──────────────────────────────────────────────────┤
│             MCP stdio (FastMCP)                   │
│   6 个 MCP 工具 (convert/precheck/parse/          │
│   apply/export/query_task_status)                │
├────────────────┬─────────────────────────────────┤
│  task_manager  │  任务生命周期 · 工作目录 · JSON缓存 │
├────────────────┴─────────────────────────────────┤
│         === 内部业务模块 (非 MCP 工具) ===          │
├───────────────────┬──────────────────────────────┤
│  docx_reader      │  python-docx 封装             │
│  precheck         │  四维度评分 → 模式分流         │
│  structure_parser │  双层标题识别 (Named+编号)     │
│  style_applier    │  L1+L2 操作执行               │
│  format_exporter  │  docx 保存 (PDF 待 Phase 2)   │
│  report_generator │  排版报告生成 (内部函数)       │
├───────────────────┴──────────────────────────────┤
│  python-docx · PyMuPDF(Phase2) · LibreOffice(Phase2) │
└──────────────────────────────────────────────────┘
```

---

## 三、MVP 数据流

```
convert_document_to_docx    →  taskId + source_converted.docx
        ↓
precheck_document_layout    →  precheck_result.json (含 recommendedMode)
        ↓
        ├─ recommendedMode = rule     → 正常流程
        ├─ recommendedMode = hybrid   → MVP 降级：强制 rule 模式
        └─ recommendedMode = llm      → MVP 降级：强制 rule 模式
        ↓
parse_document_structure    →  paragraphs.json (纯规则，parseMode 锁定 rule)
  (parseMode=rule 强制)         ambiguous.json (低置信度段落写入，标记待人工核对)
                                resolve_structure_ambiguity 暂不实现
        ↓
apply_document_layout       →  layout_output.docx
        ↓
export_document_to_format   →  final.docx (PDF 待 Phase 2)
        ↓
Claude 调用 query_task_status →  读取任务产物路径、状态
Claude 内部调用 generate_layout_report →  report.md
```

### MVP 降级逻辑

- precheck 若输出 `hybrid` 或 `llm` 模式，parse_document_structure 强制锁定 `parseMode=rule`
- 忽略推荐模式，模糊段落仅写入 `ambiguous.json`，不触发 LLM 流程
- 报告内标记"待人工核对"，`resolve_structure_ambiguity` 工具暂不实现

---

## 四、任务工作目录

```
/tmp/layout_task_{uuid}/
├── meta.json              # 状态、时间戳、源文件路径
├── source_converted.docx  # 输入文档副本
├── precheck_result.json   # 预检结果
├── structure/
│   ├── paragraphs.json    # 段落结构 (≤500段落/片)
│   └── ambiguous.json     # 低置信度段落
├── layout_output.docx     # 排版输出（Canonical Format，唯一中间态）
├── exports/               # 多格式导出产物目录（Phase 3 启用）
├── report.md              # 排版报告
└── (Phase 3: output.pdf, output.tex, output.html)
```

---

## 五、核心数据契约

### 5.1 precheck_result.json

```json
{
  "taskId": "uuid",
  "totalScore": 72,
  "recommendedMode": "hybrid",
  "dimensionScores": {
    "styleStandardization": 30,
    "structureRegularity": 20,
    "formatConsistency": 12,
    "elementCompatibility": 10
  },
  "riskList": [
    {
      "level": 1,
      "category": "format",
      "description": "12处手动空格缩进",
      "autoFixable": true,
      "requiresLevel3": false
    }
  ],
  "basicStats": {
    "totalParagraphs": 256,
    "headingCount": 32,
    "tableCount": 8,
    "imageCount": 12,
    "floatingImageCount": 6,
    "textBoxCount": 2,
    "footnoteCount": 5,
    "mathFormulaCount": 3,
    "estimatedLatexFidelity": "medium"
  }
}
```

> **MVP 边界说明**：`floatingImageCount`、`textBoxCount`、`footnoteCount` 仅做统计告警，MVP 不执行 L3 转换。`mathFormulaCount` 和 `estimatedLatexFidelity` 为 Phase 3 LaTeX 导出预评估使用，MVP 仅统计，不触发导出流程。

### 5.2 paragraphs.json（v3.1 完整结构）

```json
{
  "version": "1.0",
  "taskId": "uuid",
  "totalCount": 256,
  "shardIndex": 0,
  "shardTotal": 1,
  "paragraphs": [
    {
      "paraId": 0,
      "paraIndex": 0,
      "text": "第一章 绪论",
      "styleNameRaw": "Heading 1",
      "resolvedType": "heading",
      "resolvedLevel": 1,
      "confidence": 1.0,
      "isAmbiguous": false,
      "resolvedByLLM": false,
      "llmReasoning": null,
      "formatFeatures": {
        "fontSize": 16,
        "bold": true,
        "alignment": "center",
        "firstLineIndent": 0,
        "spaceBefore": 12,
        "spaceAfter": 6
      },
      "runs": [
        {
          "text": "第一章 绪论",
          "bold": true,
          "italic": false,
          "underline": false,
          "fontSize": 16,
          "fontNameChinese": "黑体",
          "fontNameWestern": "Times New Roman",
          "color": null,
          "superscript": false,
          "subscript": false
        }
      ]
    }
  ]
}
```

> **分片规则**：`totalCount` 超过 500 条时自动拆分新文件，`shardIndex` 自增，`shardTotal` 记录总分片数。`resolvedByLLM` 和 `llmReasoning` 为 Phase 3 字段，MVP 始终为 `false`/`null`。`runs[]` 记录段落内每个 run 的完整字体详情。

### 5.3 ambiguous.json

```json
{
  "taskId": "uuid",
  "ambiguousCount": 1,
  "items": [
    {
      "paraId": 47,
      "text": "2.3 研究方法",
      "candidates": [
        {"type": "heading", "level": 2, "confidence": 0.61},
        {"type": "heading", "level": 3, "confidence": 0.38}
      ],
      "contextBefore": "...",
      "contextAfter": "...",
      "ruleEvidence": "字号14pt，加粗，编号2.x",
      "resolution": "pending_manual"
    }
  ]
}
```

> `ambiguousCount` 为顶层统计字段，方便 `report_generator` 直接读取，无需遍历 items。

---

## 六、模块接口

### 6.1 模块依赖

```
mcp_server.py ──→ task_manager.py
     │                │
     ├──→ docx_reader.py (python-docx)
     ├──→ precheck.py ──→ docx_reader
     ├──→ structure_parser.py ──→ docx_reader + task_manager
     ├──→ style_applier.py ──→ docx_reader + task_manager
     ├──→ format_exporter.py ──→ docx_reader
     └──→ report_generator.py ──→ task_manager (仅读中间产物)
```

### 6.2 TaskManager

```python
class TaskManager:
    # 任务生命周期
    def create_task(self, source_path: str) -> str          # 返回 taskId
    def get_task_dir(self, task_id: str) -> Path            # 返回工作目录
    def get_meta(self, task_id: str) -> dict                # 读取 meta.json
    def update_meta(self, task_id: str, **kwargs) -> None   # 更新状态
    def task_exists(self, task_id: str) -> bool             # 校验任务
    def cleanup_expired(self, max_age_hours: int = 168)     # 清理过期任务 (7天)

    # 通用 JSON 读写
    def save_json(self, task_id: str, name: str, data: Any) -> None
    def load_json(self, task_id: str, name: str) -> Any

    # 分片段落专用接口
    def save_paragraph_chunk(self, task_id: str, page_index: int, data: dict) -> None
    def load_paragraph_chunk(self, task_id: str, page_index: int) -> dict
```

### 6.3 docx_reader

```python
def read_docx(path: str) -> Document
def extract_paragraphs(doc: Document) -> list[ParaData]
def extract_font_format(run) -> FontFormat
def extract_paragraph_format(para) -> ParaFormat
def save_docx(doc: Document, path: str) -> None
```

### 6.4 precheck

```python
def run_precheck(doc: Document, thresholds: ScoreThreshold) -> PrecheckResult
def score_style_standardization(doc: Document) -> int      # 0~40分
def score_structure_regularity(doc: Document) -> int       # 0~25分
def score_format_consistency(doc: Document) -> int         # 0~20分
def score_element_compatibility(doc: Document) -> int      # 0~15分
def detect_risks(doc: Document) -> list[Risk]              # 四类风险扫描
def compute_basic_stats(doc: Document) -> BasicStats
```

### 6.5 structure_parser

```python
def parse_structure(
    doc: Document,
    task_id: str,
    parse_mode: str = "rule",  # MVP 强制 rule
    task_manager: TaskManager = None
) -> ParseResult

# 第1层：Named Style 判定 → 置信度 1.0
def detect_by_named_style(para) -> HeadingResult | None

# 第2层：编号规则判定 → 置信度 0.8~0.9
def detect_by_numbering_pattern(para) -> HeadingResult | None

# 汇聚判定：低于 0.7 → 写入 ambiguous.json
def classify_paragraph(para, named_result, numbering_result) -> ParaClassification
```

### 6.6 style_applier

```python
def apply_layout(
    doc: Document,
    style_config: StyleConfig,
    structure_data: list[ParaItem],
    enable_l3: bool = False  # MVP 始终 False
) -> LayoutResult

# L1 操作
def apply_font_uniform(doc, style_config) -> int
def apply_spacing_uniform(doc, style_config) -> int
def apply_alignment_uniform(doc, style_config) -> int
def apply_table_borders(doc, style_config) -> int
def normalize_full_half_width(doc) -> int

# L2 操作
def merge_consecutive_blank_lines(doc) -> int       # ≥3空行→1
def trim_paragraph_edges(doc) -> int                # 首尾空格
def merge_adjacent_runs(doc) -> int                 # 同格式run合并
def convert_manual_indent_to_para_indent(doc) -> int # 行首空格→段落缩进

# headingFallback（v3.1 新增）
def apply_heading_fallback(doc, style_config) -> int
# 策略：heading4~6 未配置时默认 inherit_parent，继承父级字号-2pt，最小 9pt
```

### 6.7 format_exporter

```python
def export_to_docx(doc: Document, output_path: str, update_fields: bool = True) -> None
def export_to_pdf(input_path: str, output_path: str) -> None  # Phase 2
```

### 6.8 report_generator（内部函数，非 MCP 工具）

```python
def generate_report(
    task_id: str,
    task_manager: TaskManager,
    output_format: str = "markdown"
) -> str  # 返回报告路径
```

---

## 七、MCP 工具清单（6 个）

| # | 工具名 | 类型 | 说明 |
|---|--------|------|------|
| 1 | `convert_document_to_docx` | 对外 | 格式统一转换 + 懒创建任务 |
| 2 | `precheck_document_layout` | 对外 | 预检评分 + 模式分流 |
| 3 | `parse_document_structure` | 对外 | 文档结构解析（MVP 纯规则） |
| 4 | `apply_document_layout` | 对外 | L1+L2 排版执行 |
| 5 | `export_document_to_format` | 对外 | 多格式导出 |
| 6 | `query_task_status` | 对外 | 任务状态查询 + 中间产物路径 |
| - | `generate_layout_report` | 内部 | 排版报告生成（非 MCP 工具） |
| - | `resolve_structure_ambiguity` | Phase 3 | 模糊段落确认（MVP 不实现） |
| - | `format_document_references` | Phase 3 | 参考文献格式化（MVP 不实现） |

---

## 八、错误处理

### 三层模型

1. **MCP 工具入口层** — 捕获所有异常，转为标准错误响应：`{"success": false, "errorCode": "...", "message": "..."}`
2. **业务模块层** — 可恢复的记 warning 继续；不可恢复的抛自定义异常带 errorCode
3. **底层库层** — python-docx 原生异常被业务层捕获后包装

### MVP 错误码

| errorCode | 含义 | 触发场景 |
|-----------|------|---------|
| `FILE_NOT_FOUND` | 源文件不存在 | convert 传入无效路径 |
| `UNSUPPORTED_FORMAT` | 不支持的格式 | 非 .docx 拓展名（MVP） |
| `CORRUPTED_DOCX` | docx 损坏 | python-docx 解析失败 |
| `TASK_NOT_FOUND` | taskId 不存在 | 无效/已过期的 taskId |
| `STYLE_CONFIG_INVALID` | 样式配置不符合 Schema | apply 收到错误配置 |
| `INTERNAL_ERROR` | 未预期内部错误 | 兜底异常 |

---

## 九、测试策略

### 分层与覆盖目标

- **单元测试**：核心模块（parser / precheck / style_applier）> 80%，整体 > 70%
- **集成测试**：每个 MCP 工具完整链路，验证 JSON Schema 输出
- **端到端测试**：3~5 份典型样本，全链路验证

### 测试目录结构

```
tests/
├── unit/
│   ├── test_task_manager.py
│   ├── test_docx_reader.py
│   ├── test_structure_parser.py
│   ├── test_precheck.py
│   ├── test_style_applier.py
│   └── test_report_generator.py
├── integration/
│   ├── test_mcp_convert.py
│   ├── test_mcp_precheck.py
│   ├── test_mcp_parse.py
│   ├── test_mcp_apply.py
│   ├── test_mcp_export.py
│   └── test_mcp_query_status.py
└── e2e/
    ├── conftest.py
    ├── test_standard_thesis.py
    ├── test_manual_format.py
    ├── test_no_numbering.py
    └── samples/
```

---

## 十、项目文件结构

```
Project4/
├── pyproject.toml
├── README.md
├── docs/
│   └── superpowers/
│       └── specs/
│           └── 2026-06-30-mvp-design.md
├── src/
│   ├── __init__.py
│   ├── mcp_server.py
│   ├── task_manager.py
│   ├── error_codes.py
│   ├── converters/
│   │   ├── __init__.py
│   │   └── docx_reader.py
│   ├── analyzer/
│   │   ├── __init__.py
│   │   ├── precheck.py
│   │   └── structure_parser.py
│   ├── layout/
│   │   ├── __init__.py
│   │   └── style_applier.py
│   ├── exporter/
│   │   ├── __init__.py
│   │   └── format_exporter.py
│   └── report/
│       ├── __init__.py
│       └── report_generator.py
└── tests/
    ├── __init__.py
    ├── conftest.py
    ├── unit/ ...
    ├── integration/ ...
    └── e2e/ ...
```

---

## 十一、MVP 不包含的能力（明确边界）

- 不实现 `resolve_structure_ambiguity`（Phase 3）
- 不实现 `format_document_references`（Phase 3）
- 不支持 .doc / .pdf 输入（Phase 2）
- 不支持 OCR（Phase 2）
- 不支持 PDF 导出（Phase 2）
- 不执行 L3 操作（浮动图转嵌入、文本框提取等）
- 不调用任何外部 LLM API
- precheck 推荐 hybrid/llm 模式时强制降级为 rule

---

## 十二、遗漏项自审

- [x] 无 TBD/TODO 占位符
- [x] 架构图与模块列表一致（6 个 MCP 工具 + 6 个内部模块）
- [x] 数据流含分支逻辑（MVP 降级标注）
- [x] 错误码覆盖 MVP 已知异常场景
- [x] 测试目标量化（>80% 核心 / >70% 整体）
- [x] MVP 边界明确（不含 Phase 2/3 功能）
