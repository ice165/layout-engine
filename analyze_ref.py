"""从参考文档提取样式配置，然后应用到目标文档"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
from docx import Document
from docx.shared import Pt, Inches, Cm, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from collections import Counter

ref_path = r"D:\Claude Code\Project3\参考3：宠物医院管理系统_参考.docx"

doc = Document(ref_path)

print("=" * 60)
print("参考文档格式分析")
print("=" * 60)

# 1. 页面设置
print("\n--- 页面设置 ---")
for i, section in enumerate(doc.sections):
    print(f"Section {i}: "
          f"width={section.page_width}, height={section.page_height}, "
          f"left={section.left_margin}, right={section.right_margin}, "
          f"top={section.top_margin}, bottom={section.bottom_margin}")

# 2. 样式分析
print("\n--- 段落样式分析 ---")
style_counter = Counter()
font_counter = Counter()
font_size_counter = Counter()
alignment_counter = Counter()
bold_count = 0
total_runs = 0

heading_styles = {}

for para in doc.paragraphs:
    style_name = para.style.name if para.style else "None"
    style_counter[style_name] += 1

    # 分析字体格式
    for run in para.runs:
        total_runs += 1
        if run.font.name:
            font_counter[run.font.name] += 1
        if run.font.size:
            font_size_counter[run.font.size] += 1
        if run.bold:
            bold_count += 1

    # 对齐方式
    if para.alignment:
        alignment_counter[str(para.alignment)] += 1

    # 收集标题样式
    if style_name.startswith("Heading") or style_name.startswith("标题") or "heading" in style_name.lower():
        if style_name not in heading_styles:
            heading_styles[style_name] = {
                "runs": [],
                "alignment": str(para.alignment) if para.alignment else None
            }
        for run in para.runs:
            if run.font.name or run.font.size:
                heading_styles[style_name]["runs"].append({
                    "font": run.font.name,
                    "size": str(run.font.size) if run.font.size else None,
                    "bold": run.bold,
                })

print(f"Top 10 段落样式: {style_counter.most_common(10)}")
print(f"Top 10 字体: {font_counter.most_common(10)}")
print(f"Top 10 字号: {[(str(k), v) for k, v in font_size_counter.most_common(10)]}")
print(f"对齐方式: {alignment_counter.most_common(10)}")
print(f"粗体比例: {bold_count}/{total_runs}")

print("\n--- 标题样式 ---")
for name, info in heading_styles.items():
    print(f"  {name}: {info}")

# 3. 分析正文样式
print("\n--- 正文格式推断 ---")
body_font = font_counter.most_common(1)[0][0] if font_counter else "宋体"
body_size = font_size_counter.most_common(1)[0][0] if font_size_counter else Pt(12)
body_align = alignment_counter.most_common(1)[0][0] if alignment_counter else "JUSTIFY"

print(f"推测正文字体: {body_font}")
print(f"推测正文字号: {body_size} ({body_size/12700}pt)")
print(f"推测对齐方式: {body_align}")

# 4. 首行缩进分析
print("\n--- 首行缩进分析 ---")
indent_counter = Counter()
for para in doc.paragraphs[:50]:  # 检查前50段
    pf = para.paragraph_format
    if pf.first_line_indent:
        indent_val = pf.first_line_indent
        indent_counter[indent_val] += 1

if indent_counter:
    most_common_indent = indent_counter.most_common(1)[0]
    print(f"最常见的首行缩进: {most_common_indent[0]} ({most_common_indent[0]/914400:.1f}字符)")
else:
    print("未检测到首行缩进")

print("\n" + "=" * 60)
print("分析完成")
print("=" * 60)
