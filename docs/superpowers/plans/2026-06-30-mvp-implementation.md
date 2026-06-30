# 多格式文档智能统一排版系统 MVP 实现计划 v2.0

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 构建可通过 MCP 协议调用的文档自动排版系统 MVP，支持 .docx 输入，完成预检分流、结构解析、L1+L2 排版执行（含 headingFallback）与导出。

**Architecture:** FastMCP stdio 传输，6 个 MCP 工具 + 6 个内部业务模块。.docx 为 Canonical Format。MVP 纯规则引擎，不接 LLM。

**Tech Stack:** Python ≥3.10, FastMCP, python-docx, Poetry, pytest + pytest-cov

**Based on:** 项目计划书 v3.1 / 设计文档 v2.0

## Global Constraints

- Python ≥ 3.10
- Poetry + pyproject.toml
- pytest + pytest-cov，核心模块覆盖率 > 80%
- FastMCP（官方 Python SDK）
- MVP 仅 .docx 输入
- MVP 不调用任何外部 LLM API
- .docx = Canonical Format（唯一内部规范格式）
- precheck 推荐 hybrid/llm 时强制降级为 rule
- 所有 MCP 错误响应：`{"success": false, "errorCode": "...", "message": "..."}`
- 段落超 500 条自动分片
- paragraphs.json 使用 v3.1 完整结构（version/shardIndex/shardTotal/runs[]/formatFeatures/resolvedByLLM/llmReasoning）
- headingFallback 默认策略：inherit_parent，字号 -2pt/级，最小 9pt
- 工作目录预留 exports/ 子目录

---

### Task 1: 项目脚手架搭建

**Files:**
- Create: `pyproject.toml`, `src/__init__.py`, `src/error_codes.py`
- Create: 全部子目录 `__init__.py`

**Interfaces:**
- Produces: Poetry 项目可 install；`ErrorCode` 枚举 + `LayoutError` 异常

- [ ] **Step 1: Poetry 初始化**

```bash
cd "D:\Claude Code\Project4"
poetry init --name "layout-mcp" --description "多格式文档智能统一排版系统 MCP Server" --python ">=3.10" --no-interaction
```

- [ ] **Step 2: 添加依赖**

```bash
poetry add mcp python-docx
poetry add --group dev pytest pytest-cov
```

- [ ] **Step 3: 创建目录结构**

```bash
mkdir -p src/{converters,analyzer,layout,exporter,report}
mkdir -p tests/{unit,integration,e2e/samples}
for d in src src/converters src/analyzer src/layout src/exporter src/report tests tests/unit tests/integration tests/e2e; do touch "$d/__init__.py"; done
```

- [ ] **Step 4: 编写 error_codes.py**

```python
"""错误码定义与自定义异常。"""
from enum import Enum

class ErrorCode(str, Enum):
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    CORRUPTED_DOCX = "CORRUPTED_DOCX"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    STYLE_CONFIG_INVALID = "STYLE_CONFIG_INVALID"
    INTERNAL_ERROR = "INTERNAL_ERROR"

class LayoutError(Exception):
    def __init__(self, error_code: ErrorCode, message: str) -> None:
        self.error_code = error_code
        self.message = message
        super().__init__(f"[{error_code.value}] {message}")
```

- [ ] **Step 5: 验证环境**

```bash
poetry run python -c "from src.error_codes import ErrorCode, LayoutError; print('OK')"
# Expected: OK
poetry run pytest --version
```

- [ ] **Step 6: Git 初始化 + 提交**

```bash
git init && git add -A && git commit -m "chore: scaffold project — Poetry + dirs + error codes

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

### Task 2: TaskManager — 任务生命周期

**Files:**
- Create: `src/task_manager.py`, `tests/unit/test_task_manager.py`, `tests/conftest.py`

**Interfaces:**
- Produces: `TaskManager` — `create_task`, `get_task_dir`, `get_meta`, `update_meta`, `save_json`, `load_json`, `save_paragraph_chunk`, `load_paragraph_chunk`, `task_exists`, `cleanup_expired`

- [ ] **Step 1: 编写失败测试**

`tests/unit/test_task_manager.py`:

```python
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
```

- [ ] **Step 2: 确认全部 FAIL (ImportError)**

```bash
poetry run pytest tests/unit/test_task_manager.py -v
```

- [ ] **Step 3: 实现 TaskManager**

```python
"""任务状态管理。"""
from __future__ import annotations
import json, shutil, uuid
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
        path = self._task_dir(task_id) / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    def load_json(self, task_id: str, filename: str) -> Any:
        path = self._task_dir(task_id) / filename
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
        return self.base_dir / f"layout_task_{task_id}"

    def _write_meta(self, task_id: str, meta: dict) -> None:
        (self._task_dir(task_id) / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
```

`tests/conftest.py`:

```python
from pathlib import Path
import pytest
from src.task_manager import TaskManager

@pytest.fixture
def tmp_task_manager(tmp_path: Path) -> TaskManager:
    return TaskManager(base_dir=tmp_path)
```

- [ ] **Step 4: 测试通过**

```bash
poetry run pytest tests/unit/test_task_manager.py -v
# Expected: 8 PASS (含 exports/ 目录测试)
```

- [ ] **Step 5: 提交**

```bash
git add src/task_manager.py tests/unit/test_task_manager.py tests/conftest.py
git commit -m "feat: add TaskManager with exports/ dir and v3.1 chunked storage"
```

---

### Task 3: docx_reader — python-docx 封装（v3.1 runs[] 结构）

**Files:**
- Create: `src/converters/docx_reader.py`, `tests/unit/test_docx_reader.py`

**Interfaces:**
- Consumes: python-docx
- Produces: `read_docx`, `extract_paragraphs` → `list[ParaData]` (含 `runs[]`), `extract_run_detail` → `RunDetail`, `save_docx`
- Dataclasses: `RunDetail`, `FormatFeatures`, `ParaData`（匹配 v3.1 paragraphs.json）

- [ ] **Step 1: 编写失败测试**

```python
from docx import Document
from docx.shared import Pt
from src.converters.docx_reader import read_docx, extract_paragraphs, save_docx, RunDetail

class TestDocxReader:
    def test_extract_includes_runs_array(self):
        doc = Document()
        p = doc.add_paragraph("测试")
        run = p.runs[0]; run.font.size = Pt(14); run.font.bold = True
        items = extract_paragraphs(doc)
        assert len(items) == 1
        assert len(items[0].runs) == 1
        r = items[0].runs[0]
        assert isinstance(r, RunDetail)
        assert r.text == "测试"
        assert r.fontSize == 14.0
        assert r.bold is True

    def test_format_features_extracted(self):
        doc = Document()
        doc.add_paragraph("body")
        items = extract_paragraphs(doc)
        ff = items[0].formatFeatures
        assert ff.alignment == "left"
        assert ff.fontSize is not None

    def test_resolved_by_llm_defaults_false(self):
        doc = Document(); doc.add_paragraph("x")
        items = extract_paragraphs(doc)
        assert items[0].resolvedByLLM is False
        assert items[0].llmReasoning is None
```

- [ ] **Step 2: 确认 FAIL**

- [ ] **Step 3: 实现 v3.1 结构**

```python
"""python-docx 封装 — v3.1 完整数据结构。"""
from __future__ import annotations
from dataclasses import dataclass, field
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn

@dataclass
class RunDetail:
    text: str = ""
    bold: bool = False; italic: bool = False; underline: bool = False
    fontSize: float | None = None
    fontNameChinese: str = ""; fontNameWestern: str = ""
    color: str | None = None
    superscript: bool = False; subscript: bool = False

@dataclass
class FormatFeatures:
    fontSize: float | None = None; bold: bool = False
    alignment: str = "left"
    firstLineIndent: float = 0.0; spaceBefore: float = 0.0; spaceAfter: float = 0.0

@dataclass
class ParaData:
    paraId: int; paraIndex: int
    text: str; styleNameRaw: str = ""
    resolvedType: str = "body"; resolvedLevel: int = 0
    confidence: float = 0.0; isAmbiguous: bool = False
    resolvedByLLM: bool = False; llmReasoning: str | None = None
    formatFeatures: FormatFeatures = field(default_factory=FormatFeatures)
    runs: list[RunDetail] = field(default_factory=list)

_ALIGN_MAP = {WD_ALIGN_PARAGRAPH.LEFT: "left", WD_ALIGN_PARAGRAPH.CENTER: "center", WD_ALIGN_PARAGRAPH.RIGHT: "right", WD_ALIGN_PARAGRAPH.JUSTIFY: "justify"}

def read_docx(path: str) -> Document:
    return Document(path)

def extract_paragraphs(doc: Document) -> list[ParaData]:
    result = []
    idx = 0; para_id = 0
    for para in doc.paragraphs:
        text = para.text
        if not text and not _has_image(para): continue
        runs = [extract_run_detail(r) for r in para.runs] if para.runs else []
        ff = extract_format_features(para)
        pd = ParaData(paraId=para_id, paraIndex=idx, text=text, styleNameRaw=para.style.name if para.style else "", formatFeatures=ff, runs=runs)
        result.append(pd); para_id += 1; idx += 1
    return result

def extract_run_detail(run) -> RunDetail:
    rd = RunDetail(text=run.text or "")
    if run.font.size: rd.fontSize = run.font.size.pt
    rd.bold = bool(run.font.bold); rd.italic = bool(run.font.italic)
    rPr = run._element.rPr
    if rPr is not None:
        fe = rPr.find(qn("w:rFonts"))
        if fe is not None:
            rd.fontNameWestern = fe.get(qn("w:ascii"), "")
            rd.fontNameChinese = fe.get(qn("w:eastAsia"), "") or fe.get(qn("w:hAnsi"), "")
        va = rPr.find(qn("w:vertAlign"))
        if va is not None:
            v = va.get(qn("w:val"))
            if v == "superscript": rd.superscript = True
            elif v == "subscript": rd.subscript = True
    return rd

def extract_format_features(para) -> FormatFeatures:
    ff = FormatFeatures()
    ff.alignment = _ALIGN_MAP.get(para.alignment, "left")
    pf = para.paragraph_format
    if pf.line_spacing:
        try: ff.lineSpacing = float(pf.line_spacing)
        except TypeError: pass
    try:
        if pf.first_line_indent: ff.firstLineIndent = pf.first_line_indent.pt * 20 / 360
    except: pass
    try:
        if pf.space_before: ff.spaceBefore = pf.space_before.pt
    except: pass
    try:
        if pf.space_after: ff.spaceAfter = pf.space_after.pt
    except: pass
    if para.runs:
        r = para.runs[0]
        if r.font.size: ff.fontSize = r.font.size.pt
        ff.bold = bool(r.font.bold)
    return ff

def save_docx(doc: Document, path: str) -> None:
    doc.save(path)

def _has_image(para) -> bool:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    return len(para._element.findall(f"{{{ns}}}r/{{{ns}}}drawing")) > 0
```

- [ ] **Step 4: 测试通过**

- [ ] **Step 5: 提交**

```bash
git add src/converters/docx_reader.py tests/unit/test_docx_reader.py
git commit -m "feat: add docx_reader with v3.1 ParaData (runs[], formatFeatures, resolvedByLLM)"
```

---

### Task 4: precheck — 评分引擎（v3.1 新增 mathFormulaCount）

**Files:**
- Create: `src/analyzer/precheck.py`, `tests/unit/test_precheck.py`

**Interfaces:**
- Consumes: `docx_reader` (Document)
- Produces: `run_precheck(doc, thresholds) -> dict` — 含 `mathFormulaCount`, `estimatedLatexFidelity`

- [ ] **Step 1: 测试（含新字段）**

```python
from docx import Document
from src.analyzer.precheck import run_precheck, score_style_standardization

class TestPrecheck:
    def test_returns_math_count(self):
        doc = Document(); doc.add_paragraph("test", style="Normal")
        r = run_precheck(doc)
        assert "mathFormulaCount" in r["basicStats"]
        assert "estimatedLatexFidelity" in r["basicStats"]

    def test_zero_formula_is_high_fidelity(self):
        doc = Document(); doc.add_paragraph("test")
        r = run_precheck(doc)
        assert r["basicStats"]["estimatedLatexFidelity"] == "high"

    def test_named_style_scores_high(self):
        doc = Document(); doc.add_paragraph("Ch1", style="Heading 1")
        doc.add_paragraph("body", style="Normal")
        s = score_style_standardization(doc)
        assert s >= 30
```

- [ ] **Step 2: 确认 FAIL**

- [ ] **Step 3: 实现**

```python
"""预检评分 — v3.1 (含 mathFormulaCount + estimatedLatexFidelity)。"""
from __future__ import annotations
import re
from collections import Counter
from typing import Any
from docx import Document
from docx.oxml.ns import qn

DEFAULT_THRESHOLDS = {"ruleMin": 80, "hybridMin": 55}
HEADING_STYLES = {f"Heading {i}" for i in range(1,7)} | {f"标题 {i}" for i in range(1,7)} | {f"标题{i}" for i in range(1,7)}

def run_precheck(doc: Document, thresholds: dict | None = None) -> dict:
    t = thresholds or DEFAULT_THRESHOLDS
    dims = {"styleStandardization": score_style_standardization(doc), "structureRegularity": score_structure_regularity(doc), "formatConsistency": score_format_consistency(doc), "elementCompatibility": score_element_compatibility(doc)}
    total = sum(dims.values())
    mode = "rule" if total >= t["ruleMin"] else ("hybrid" if total >= t["hybridMin"] else "llm")
    stats = compute_basic_stats(doc)
    return {"totalScore": total, "recommendedMode": mode, "dimensionScores": dims, "riskList": detect_risks(doc), "basicStats": stats}

def score_style_standardization(doc: Document) -> int:
    total = len(doc.paragraphs) or 1
    named = sum(1 for p in doc.paragraphs if (p.style.name if p.style else "") in HEADING_STYLES or (p.style.name if p.style else "").startswith("Heading") or (p.style.name if p.style else "") not in ("", "Normal"))
    return min(40, int(named / total * 40))

def score_structure_regularity(doc: Document) -> int:
    patterns = []
    for p in doc.paragraphs:
        m = re.match(r"^(?:第[一二三四五六七八九十\d]+章|[一二三四五六七八九十]+[、．.]|\d+(?:\.\d+)*[.、\s]|[（(]\d+[)）])", p.text.strip())
        if m: patterns.append(m.group())
    if len(patterns) < 2: return 10
    c = Counter(patterns)
    return min(25, int(10 + c.most_common(1)[0][1] / len(patterns) * 15))

def score_format_consistency(doc: Document) -> int:
    sizes = []
    for p in doc.paragraphs:
        for r in p.runs:
            if r.font.size: sizes.append(r.font.size.pt)
    if len(sizes) < 2: return 20
    avg = sum(sizes) / len(sizes)
    cv = (sum((s - avg) ** 2 for s in sizes) / len(sizes)) ** 0.5 / avg if avg else 1.0
    return max(0, min(20, int(20 * (1 - cv))))

def score_element_compatibility(doc: Document) -> int:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    total = len(doc.paragraphs) or 1
    problems = 0
    for p in doc.paragraphs:
        for d in p._element.findall(f".//{{{ns}}}drawing"):
            if d.find(f".//{qn('wp:anchor')}") is not None: problems += 1
    return max(0, min(15, 15 - int(problems / total * 100)))

def detect_risks(doc: Document) -> list[dict]:
    risks = []
    manual = sum(1 for p in doc.paragraphs if (p.text or "").startswith(("  ", "　")))
    if manual: risks.append({"level": 1, "category": "format", "description": f"{manual}处手动空格缩进", "autoFixable": True, "requiresLevel3": False})
    return risks

def compute_basic_stats(doc: Document) -> dict:
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    heading = sum(1 for p in doc.paragraphs if (p.style.name if p.style else "") in HEADING_STYLES)
    total_img = sum(len(p._element.findall(f".//{{{ns}}}drawing")) for p in doc.paragraphs)
    floating = 0
    for p in doc.paragraphs:
        for d in p._element.findall(f".//{{{ns}}}drawing"):
            if d.find(f".//{qn('wp:anchor')}") is not None: floating += 1
    # v3.1: 数学公式计数（OMML 对象检测）
    math_count = 0
    for p in doc.paragraphs:
        math_count += len(p._element.findall(f".//{{{ns}}}oMath"))
        math_count += len(p._element.findall(f".//{{{ns}}}oMathPara"))
    # 脚注计数
    footnote_count = 0
    try:
        fp = doc.part.element.find(f".//{{{ns}}}footnotes")
        if fp is not None: footnote_count = max(0, len(fp.findall(f"{{{ns}}}footnote")) - 1)
    except: pass
    # v3.1: LaTeX 保真度预估
    if math_count == 0: fidelity = "high"
    elif math_count <= 5: fidelity = "medium"
    else: fidelity = "low"
    return {"totalParagraphs": len([p for p in doc.paragraphs if p.text.strip()]), "headingCount": heading, "tableCount": len(doc.tables), "imageCount": total_img, "floatingImageCount": floating, "textBoxCount": 0, "footnoteCount": footnote_count, "mathFormulaCount": math_count, "estimatedLatexFidelity": fidelity}
```

- [ ] **Step 4: 测试通过** → `poetry run pytest tests/unit/test_precheck.py -v`

- [ ] **Step 5: 提交**

---

### Task 5: structure_parser — 双层标题识别（v3.1 输出结构）

**Files:**
- Create: `src/analyzer/structure_parser.py`, `tests/unit/test_structure_parser.py`

**Interfaces:**
- Consumes: `docx_reader` (Document, ParaData), `task_manager`
- Produces: 按 v3.1 结构输出 paragraphs.json（version/shardIndex/shardTotal/paragraphs[]/runs[]/formatFeatures/resolvedByLLM/llmReasoning）

- [ ] **Step 1: 测试**

```python
from docx import Document
from src.analyzer.structure_parser import parse_structure, detect_by_numbering_pattern

class TestParser:
    def test_numbering_chinese_chapter(self):
        r = detect_by_numbering_pattern("第一章 概述")
        assert r["type"] == "heading" and r["level"] == 1

    def test_numbering_arabic_section(self):
        r = detect_by_numbering_pattern("1.1 背景")
        assert r["type"] == "heading" and r["level"] == 2

    def test_output_has_v31_fields(self, tmp_task_manager):
        doc = Document(); doc.add_paragraph("第一章", style="Heading 1"); doc.add_paragraph("body")
        tid = tmp_task_manager.create_task("/t.docx")
        result = parse_structure(doc, tid, "rule", tmp_task_manager)
        chunk = tmp_task_manager.load_paragraph_chunk(tid, 0)
        assert chunk["version"] == "1.0"
        assert "shardIndex" in chunk
        assert "shardTotal" in chunk
        assert "paragraphs" in chunk
        p0 = chunk["paragraphs"][0]
        assert "runs" in p0
        assert "formatFeatures" in p0
        assert "resolvedByLLM" in p0

    def test_mvp_forces_rule_mode(self, tmp_task_manager):
        doc = Document(); doc.add_paragraph("x")
        tid = tmp_task_manager.create_task("/t.docx")
        r = parse_structure(doc, tid, "hybrid", tmp_task_manager)
        assert r["parseModeUsed"] == "rule"
```

- [ ] **Step 2: 确认 FAIL** → **Step 3: 实现**（代码同 v3.0 版本 + v3.1 输出格式调整）

核心变更：`_para_to_dict` 输出改为 v3.1 结构：
```python
def _para_to_dict(item: ParaData) -> dict:
    return {
        "paraId": item.paraId, "paraIndex": item.paraIndex,
        "text": item.text, "styleNameRaw": item.styleNameRaw,
        "resolvedType": item.resolvedType, "resolvedLevel": item.resolvedLevel,
        "confidence": item.confidence, "isAmbiguous": item.isAmbiguous,
        "resolvedByLLM": item.resolvedByLLM, "llmReasoning": item.llmReasoning,
        "formatFeatures": {"fontSize": item.formatFeatures.fontSize, "bold": item.formatFeatures.bold, "alignment": item.formatFeatures.alignment, "firstLineIndent": item.formatFeatures.firstLineIndent, "spaceBefore": item.formatFeatures.spaceBefore, "spaceAfter": item.formatFeatures.spaceAfter},
        "runs": [{"text": r.text, "bold": r.bold, "italic": r.italic, "underline": r.underline, "fontSize": r.fontSize, "fontNameChinese": r.fontNameChinese, "fontNameWestern": r.fontNameWestern, "color": r.color, "superscript": r.superscript, "subscript": r.subscript} for r in item.runs],
    }
```
分片数据包装：`{"version": "1.0", "taskId": task_id, "totalCount": total, "shardIndex": page_index, "shardTotal": total_shards, "paragraphs": [...]}`

- [ ] **Step 4: 测试通过** → **Step 5: 提交**

---

### Task 6: style_applier — L1+L2 + headingFallback

**Files:**
- Create: `src/layout/style_applier.py`, `tests/unit/test_style_applier.py`

**Interfaces:**
- Consumes: `docx_reader` (Document)
- Produces: L1+L2 操作 + `apply_heading_fallback(doc, style_config) -> int`

- [ ] **Step 1: 测试（含 headingFallback）**

```python
from docx import Document
from docx.shared import Pt
from src.layout.style_applier import apply_heading_fallback, normalize_full_half_width

STYLE_CONFIG = {
    "body": {"chineseFontName": "宋体", "fontSize": 12.0, "lineSpacing": 1.5},
    "heading1": {"chineseFontName": "黑体", "fontSize": 16.0, "bold": True},
    "heading2": {"chineseFontName": "黑体", "fontSize": 14.0, "bold": True},
    "heading3": {"chineseFontName": "黑体", "fontSize": 13.0, "bold": True},
    "headingFallback": {"strategy": "inherit_parent"},
}

class TestHeadingFallback:
    def test_heading4_inherits_from_heading3(self):
        doc = Document()
        doc.add_paragraph("H4", style="Heading 4")
        count = apply_heading_fallback(doc, STYLE_CONFIG)
        assert count == 1
        run = doc.paragraphs[0].runs[0]
        # 继承 heading3 的 13pt - 2pt = 11pt
        assert run.font.size == Pt(11)

    def test_heading5_decrements_further(self):
        doc = Document()
        doc.add_paragraph("H5", style="Heading 5")
        apply_heading_fallback(doc, STYLE_CONFIG)
        assert doc.paragraphs[0].runs[0].font.size == Pt(9)  # 13-2-2, min 9pt

    def test_preserve_original_does_nothing(self):
        cfg = {**STYLE_CONFIG, "headingFallback": {"strategy": "preserve_original"}}
        doc = Document()
        p = doc.add_paragraph("H4", style="Heading 4")
        p.runs[0].font.size = Pt(20)
        count = apply_heading_fallback(doc, cfg)
        assert count == 0  # preserve_original 不修改
```

- [ ] **Step 2: 确认 FAIL** → **Step 3: 实现**

```python
def apply_heading_fallback(doc: Document, style_config: dict) -> int:
    """v3.1: heading4~6 未配置时按 strategy 处理。默认 inherit_parent。"""
    fallback = style_config.get("headingFallback", {})
    strategy = fallback.get("strategy", "inherit_parent")
    if strategy == "preserve_original":
        return 0

    # 找到最后已配置的 heading 级别
    last_configured_level = 0
    last_font_size = 12.0
    last_chinese_font = "黑体"
    for lvl in range(6, 0, -1):
        key = f"heading{lvl}"
        if key in style_config and "fontSize" in style_config[key]:
            last_configured_level = lvl
            last_font_size = style_config[key]["fontSize"]
            last_chinese_font = style_config[key].get("chineseFontName", "黑体")
            break

    if last_configured_level == 0:
        return 0

    level_map = {f"Heading {i}": i for i in range(1, 7)}
    level_map.update({f"heading {i}": i for i in range(1, 7)})
    level_map.update({f"标题 {i}": i for i in range(1, 7)})
    level_map.update({f"标题{i}": i for i in range(1, 7)})

    count = 0
    for para in doc.paragraphs:
        style_name = para.style.name if para.style else ""
        level = level_map.get(style_name, 0)
        if level <= last_configured_level or level == 0:
            continue

        # inherit_parent: 字号 = 最近已配置 - 2pt × (level - last_configured_level)
        decrement = (level - last_configured_level) * 2
        target_size = max(9.0, last_font_size - decrement)

        for run in para.runs:
            run.font.size = Pt(target_size)
            rPr = run._element.get_or_add_rPr()
            rFonts = rPr.find(qn("w:rFonts"))
            if rFonts is None:
                from lxml import etree
                rFonts = etree.SubElement(rPr, qn("w:rFonts"))
            rFonts.set(qn("w:eastAsia"), last_chinese_font)
            count += 1

    return count
```

L1+L2 操作函数同 v3.0。`apply_layout` 末尾增加 `apply_heading_fallback` 调用。

- [ ] **Step 4: 测试通过** → **Step 5: 提交**

---

### Task 7: format_exporter + report_generator

**同 v3.0 版本。** 代码无变更。

---

### Task 8: mcp_server — 6 个 MCP 工具

**同 v3.0 版本，仅 export 工具返回消息更新：**

```python
if targetFormat in ("pdf", "latex", "html"):
    return _error_response("UNSUPPORTED_FORMAT", f"{targetFormat} 导出将在 Phase 2/3 中实现。当前 MVP 仅支持 docx。")
```

工具集：`convert_document_to_docx`, `precheck_document_layout`, `parse_document_structure`, `apply_document_layout`, `export_document_to_format`, `query_task_status`

---

### Task 9: 集成测试

**同 v3.0。** 5 个工具集成测试路径不变。

---

### Task 10: E2E 测试

**同 v3.0。** 3 条全链路样本不变。额外验证 v3.1 字段：
- 验证 paragraphs.json 含 `version`, `runs[]`, `formatFeatures`
- 验证 headingFallback 生效（heading4 字号 = heading3 - 2pt）

---

### Task 11: 文档收尾 + README

**同 v3.0，** 补充 v3.1 相关信息。

---

## 变更总结（v3.0 → v3.1）

| Task | 变更 |
|------|------|
| Task 2 | `create_task` 新建 `exports/` 子目录 |
| Task 3 | ParaData 升级为 v3.1 结构（RunDetail, FormatFeatures, resolvedByLLM, llmReasoning） |
| Task 4 | precheck 新增 `mathFormulaCount`, `estimatedLatexFidelity` |
| Task 5 | paragraphs.json 输出升级为 v3.1 格式（version/shardIndex/shardTotal/runs[]/formatFeatures） |
| Task 6 | 新增 `apply_heading_fallback`（inherit_parent 策略） |
| Task 8 | export 错误消息提及 Phase 3 latex/html |
