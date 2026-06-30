# Task 5 Report: structure_parser -- v3.1 双层标题识别

**日期:** 2026-06-30
**提交:** 2fcf2b2
**状态:** 完成

## 文件

| 文件 | 操作 |
|------|------|
| `src/analyzer/structure_parser.py` | 新建 |
| `tests/unit/test_structure_parser.py` | 新建 |

## 实现内容

### 双层标题识别 (Dual-Layer Heading Detection)

1. **第一层: Word 样式匹配**
   - 支持 `Heading 1-6`（大小写不敏感）
   - 支持 `标题 1-6`, `标题1-6`（中文命名）
   - 支持 `Head 1-6`, `Title 1-6` 变体
   - 置信度: 1.0

2. **第二层: 编号模式正则匹配**
   - `第X章/节/部分/篇` -- level 1
   - `1.1` / `1.1.1` -- level = 点数
   - `1.` / `1、` -- level 1
   - `(1)` / `（1）` -- level 1
   - `一、` / `二.` -- level 1
   - `（一）` / `(二)` -- level 1
   - `I.` / `II.` (罗马数字) -- level 1
   - 所有模式锚定文本开头，防止行内数字误匹配
   - 置信度: 0.85

3. **优先级**: 样式 > 编号模式

### v3.1 输出结构

`_para_to_dict()` 序列化所有 v3.1 必填字段:

```json
{
  "version": "1.0",
  "taskId": "...",
  "totalCount": N,
  "shardIndex": 0,
  "shardTotal": 1,
  "paragraphs": [{
    "paraId": 0,
    "paraIndex": 0,
    "text": "...",
    "styleNameRaw": "...",
    "resolvedType": "heading",
    "resolvedLevel": 1,
    "confidence": 1.0,
    "isAmbiguous": false,
    "resolvedByLLM": false,
    "llmReasoning": null,
    "formatFeatures": {
      "fontSize": 14.0,
      "bold": true,
      "alignment": "left",
      "firstLineIndent": 0.0,
      "spaceBefore": 0.0,
      "spaceAfter": 0.0
    },
    "runs": [{
      "text": "...",
      "bold": false,
      "italic": false,
      "underline": false,
      "fontSize": 14.0,
      "fontNameChinese": "",
      "fontNameWestern": "",
      "color": null,
      "superscript": false,
      "subscript": false
    }]
  }]
}
```

### MVP 强制 rule 模式

无论请求何种 parseMode，MVP 均强制使用 `rule`。`parseModeUsed` 字段在返回结果中反映实际使用的模式。

### 分片逻辑

复用 `TaskManager.CHUNK_SIZE = 500`，超出阈值的段落自动分片为 `paragraphs_p0000.json`, `paragraphs_p0001.json` 等。

### 公开 API

| 函数 | 说明 |
|------|------|
| `detect_by_numbering_pattern(text)` | 编号模式识别，返回 `{type, level}` 或 `None` |
| `detect_heading_by_style(style_name)` | 样式名识别，返回 level 1-6 或 `None` |
| `parse_structure(doc, task_id, parse_mode, task_manager)` | 主解析函数，输出 v3.1 paragraphs.json |

## 测试覆盖

23 个测试全部通过:
- 11 个编号模式检测测试（中文章节、阿拉伯数字、括号、中文序号、罗马数字、多级编号、正文否定匹配）
- 12 个 parse_structure 集成测试（v3.1 字段、MVP 强制 rule、样式识别、编号识别、优先级、序列化）

全库 48 测试通过，无回归。
