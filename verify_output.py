"""验证排版后文档"""
import sys
sys.stdout.reconfigure(encoding='utf-8')
from docx import Document
from collections import Counter
import os

path = r"D:\Claude Code\Project3\玩家信息管理系统分析报告_排版后.docx"
size_kb = os.path.getsize(path) / 1024
doc = Document(path)

font_counter = Counter()
size_counter = Counter()
style_counter = Counter()
for p in doc.paragraphs:
    style_counter[p.style.name] += 1
    for r in p.runs:
        if r.font.name:
            font_counter[r.font.name] += 1
        if r.font.size:
            size_counter[r.font.size] += 1

print("=== 排版后文档验证 ===")
print(f"文件大小: {size_kb:.1f} KB")
print(f"段落数: {len(doc.paragraphs)}")
print(f"Section数: {len(doc.sections)}")
print(f"样式分布: {style_counter.most_common(10)}")

print("字体分布:")
for f, c in font_counter.most_common(5):
    print(f"  {f}: {c}")

print("字号分布:")
for s, c in size_counter.most_common(5):
    pt = round(s / 12700, 1)
    print(f"  {pt}pt: {c}")

if doc.sections:
    for i, s in enumerate(doc.sections):
        pw = s.page_width / 914400 if s.page_width else 0
        ph = s.page_height / 914400 if s.page_height else 0
        print(f"Section {i}: {pw:.1f}x{ph:.1f} inches")

print("\n=== 与参考文档对比 ===")
print("参考文档特征:")
print("  正文: 宋体 12pt, 2字符缩进, 1.5倍行距, 两端对齐")
print("  一级标题: 黑体 16pt, 粗体, 居中")
print("  二级标题: 黑体 15pt, 粗体")
print()
print("排版后文档特征:")
top_font = font_counter.most_common(1)[0] if font_counter else ("N/A", 0)
top_size = size_counter.most_common(1)[0] if size_counter else (0, 0)
print(f"  主要字体: {top_font[0]} ({top_font[1]} runs)")
if top_size[0]:
    print(f"  主要字号: {round(top_size[0]/12700, 1)}pt ({top_size[1]} runs)")
print(f"  应用样式: {[s for s, c in style_counter.most_common(5)]}")
