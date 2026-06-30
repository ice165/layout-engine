### Task 1: 项目脚手架搭建

**Files:**
- Create: `pyproject.toml`
- Create: `src/__init__.py`
- Create: `src/error_codes.py`

**Interfaces:**
- Produces: 项目可 `poetry install`，`ErrorCode` 枚举和 `LayoutError` 异常可供所有后续模块导入

- [ ] **Step 1: 初始化 Poetry 项目**

```bash
cd "D:\Claude Code\Project4"
poetry init --name "layout-mcp" --description "多格式文档智能统一排版系统 MCP Server" --python ">=3.10" --no-interaction
```

- [ ] **Step 2: 添加依赖**

```bash
cd "D:\Claude Code\Project4"
poetry add mcp python-docx
poetry add --group dev pytest pytest-cov
```

- [ ] **Step 3: 创建源码目录结构**

```bash
mkdir -p "D:\Claude Code\Project4\src"
mkdir -p "D:\Claude Code\Project4\src\converters"
mkdir -p "D:\Claude Code\Project4\src\analyzer"
mkdir -p "D:\Claude Code\Project4\src\layout"
mkdir -p "D:\Claude Code\Project4\src\exporter"
mkdir -p "D:\Claude Code\Project4\src\report"
mkdir -p "D:\Claude Code\Project4\tests\unit"
mkdir -p "D:\Claude Code\Project4\tests\integration"
mkdir -p "D:\Claude Code\Project4\tests\e2e\samples"
```

```bash
# 创建所有 __init__.py
touch "D:\Claude Code\Project4\src\__init__.py"
touch "D:\Claude Code\Project4\src\converters\__init__.py"
touch "D:\Claude Code\Project4\src\analyzer\__init__.py"
touch "D:\Claude Code\Project4\src\layout\__init__.py"
touch "D:\Claude Code\Project4\src\exporter\__init__.py"
touch "D:\Claude Code\Project4\src\report\__init__.py"
touch "D:\Claude Code\Project4\tests\__init__.py"
touch "D:\Claude Code\Project4\tests\unit\__init__.py"
touch "D:\Claude Code\Project4\tests\integration\__init__.py"
touch "D:\Claude Code\Project4\tests\e2e\__init__.py"
```

- [ ] **Step 4: 编写错误码模块（无依赖，先行实现）**

`src/error_codes.py`:

```python
"""错误码定义与自定义异常。"""
from enum import Enum


class ErrorCode(str, Enum):
    """MCP 工具标准错误码。"""
    FILE_NOT_FOUND = "FILE_NOT_FOUND"
    UNSUPPORTED_FORMAT = "UNSUPPORTED_FORMAT"
    CORRUPTED_DOCX = "CORRUPTED_DOCX"
    TASK_NOT_FOUND = "TASK_NOT_FOUND"
    STYLE_CONFIG_INVALID = "STYLE_CONFIG_INVALID"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class LayoutError(Exception):
    """排版系统自定义异常，携带 errorCode 供 MCP 层转换。"""

    def __init__(self, error_code: ErrorCode, message: str) -> None:
        self.error_code = error_code
        self.message = message
        super().__init__(f"[{error_code.value}] {message}")
```

- [ ] **Step 5: 运行测试验证环境**

```bash
cd "D:\Claude Code\Project4"
poetry run python -c "from src.error_codes import ErrorCode, LayoutError; print('OK')"
# Expected: OK
poetry run pytest --version
# Expected: pytest X.X.X
```

- [ ] **Step 6: 提交**

```bash
cd "D:\Claude Code\Project4"
git init
git add -A
git commit -m "chore: scaffold project with Poetry, directory structure, and error codes

Co-Authored-By: Claude <noreply@anthropic.com>"
```

---

