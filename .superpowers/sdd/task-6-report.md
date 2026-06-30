# Task 6 完成报告: style_applier — L1+L2 + headingFallback (v3.1)

**日期:** 2026-06-30
**提交:** `4eeb073`
**方法:** TDD (Red-Green-Refactor)
**状态:** 全部通过 (73/73 测试)

---

## 新增文件

| 文件 | 行数 | 说明 |
|------|------|------|
| `src/layout/style_applier.py` | 397 | L1+L2 排版引擎 + headingFallback |
| `tests/unit/test_style_applier.py` | 268 | 25 个测试 (12 headingFallback + 6 L1 + 4 L2 + 2 编排) |

---

## L1 操作（全局统一）

| 函数 | 返回值 | 说明 |
|------|--------|------|
| `apply_font_uniform(doc, cfg)` | `int` (run 数) | 统一正文中文字体 (`eastAsia`)、西文字体、字号 |
| `apply_spacing_uniform(doc, cfg)` | `int` (段落数) | 统一正文行距、段前距、段后距 |
| `apply_alignment_uniform(doc, cfg)` | `int` (段落数) | 统一正文对齐方式 (left/center/right/justify) |
| `apply_table_borders(doc)` | `int` (单元格数) | 表格所有单元格设细边框 (0.5pt, black) |
| `normalize_full_half_width(doc)` | `int` (run 数) | 全角字母/数字/空格转半角 (U+FF21-3A, U+FF41-5A, U+FF10-19, U+3000) |

## L2 操作（局部清理）

| 函数 | 返回值 | 说明 |
|------|--------|------|
| `merge_consecutive_blank_lines(doc)` | `int` (删除数) | 连续空段落合并，仅保留首段 |
| `trim_paragraph_edges(doc)` | `int` (修改 run 数) | 去除首 run 左侧/末 run 右侧空白 |
| `merge_adjacent_runs(doc)` | `int` (合并数) | 相邻同格式 run 合并（字号+字体+粗斜体下划线） |
| `convert_manual_indent_to_para_indent(doc)` | `int` (段落数) | 行首手动空格 → 段落首行缩进 |

## v3.1 NEW: headingFallback

| 策略 | 行为 |
|------|------|
| `inherit_parent` (默认) | 找最后已配置 heading；heading4~6 字号每级 -2pt，最小 9pt；继承中文字体 |
| `preserve_original` | 不修改任何 run，返回 0 |

**示例：** heading3@13pt → heading4=11pt, heading5=9pt, heading6=9pt(clamped)

## apply_layout() 编排

按序执行（字符归一化优先）：
1. `normalize_full_half_width`
2. `trim_paragraph_edges`
3. `convert_manual_indent_to_para_indent`
4. `merge_adjacent_runs`
5. `apply_font_uniform`
6. `apply_spacing_uniform`
7. `apply_alignment_uniform`
8. `apply_table_borders`
9. `merge_consecutive_blank_lines`
10. `apply_heading_fallback`

返回: `{"operations": {...}, "totalChanges": int}`

---

## 测试覆盖

| 测试类 | 数量 | 覆盖内容 |
|--------|------|----------|
| TestHeadingFallback | 12 | inherit_parent / preserve_original / 最小9pt / 中文字体继承 / 正文不受影响 / 已配置标题不覆盖 / 多run / 最接近已配置父级 / 中文样式名 / 无配置返回0 |
| TestL1Operations | 6 | 字体统一 / 间距统一 / 对齐统一 / 表格边框 / 全半角转换 |
| TestL2Operations | 4 | 合并空行 / 去除首尾空白 / 合并相邻run / 手动缩进转换 |
| TestApplyLayout | 2 | 编排返回结构 / headingFallback 被调用 |

---

## 验证清单

- [x] 每个新函数/方法都有测试
- [x] 观察每个测试在实现前失败 (ImportError → ModuleNotFoundError)
- [x] 每个测试因功能缺失而失败（不是拼写错误）
- [x] 编写最小化代码使测试通过
- [x] 全部 73 个测试通过 (0 失败)
- [x] 输出干净（无错误/警告）
- [x] 无回归问题
