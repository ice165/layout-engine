"""layout-engine 文档排版流程脚本"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
from src.mcp_server import (
    convert_document_to_docx,
    precheck_document_layout,
    parse_document_structure,
    apply_document_layout,
    export_document_to_format,
    query_task_status,
)

def main():
    # 文件路径
    ref_docx = r"D:\Claude Code\Project3\参考3：宠物医院管理系统_参考.docx"
    target_docx = r"D:\Claude Code\Project3\玩家信息管理系统分析报告Word整理版.docx"

    # ============================================================
    # Step 1: convert_document_to_docx - 创建任务
    # ============================================================
    print("=" * 60)
    print("Step 1: convert_document_to_docx")
    print("=" * 60)

    ref_convert = convert_document_to_docx(ref_docx)
    print(f"参考文档: {json.dumps(ref_convert, ensure_ascii=False, indent=2)}")

    target_convert = convert_document_to_docx(target_docx)
    print(f"目标文档: {json.dumps(target_convert, ensure_ascii=False, indent=2)}")

    if not ref_convert.get("success") or not target_convert.get("success"):
        print("ERROR: 转换失败")
        return

    ref_task_id = ref_convert["taskId"]
    target_task_id = target_convert["taskId"]

    # ============================================================
    # Step 2: precheck_document_layout - 预检评分
    # ============================================================
    print("\n" + "=" * 60)
    print("Step 2: precheck_document_layout")
    print("=" * 60)

    ref_precheck = precheck_document_layout(ref_task_id)
    print(f"参考文档预检: {json.dumps(ref_precheck, ensure_ascii=False, indent=2)}")

    target_precheck = precheck_document_layout(target_task_id)
    print(f"目标文档预检: {json.dumps(target_precheck, ensure_ascii=False, indent=2)}")

    # ============================================================
    # Step 3: parse_document_structure - 结构解析
    # ============================================================
    print("\n" + "=" * 60)
    print("Step 3: parse_document_structure")
    print("=" * 60)

    ref_parse = parse_document_structure(ref_task_id, "rule")
    print(f"参考文档解析: {json.dumps(ref_parse, ensure_ascii=False, indent=2)}")

    target_parse = parse_document_structure(target_task_id, "rule")
    print(f"目标文档解析: {json.dumps(target_parse, ensure_ascii=False, indent=2)}")

    # ============================================================
    # Step 4: apply_document_layout - 排版
    # 使用 DEFAULT_STYLE 排版目标文档
    # ============================================================
    print("\n" + "=" * 60)
    print("Step 4: apply_document_layout")
    print("=" * 60)

    # 先对目标文档应用默认排版
    style_config = {
        "body": {
            "chineseFontName": "宋体",
            "westernFontName": "Times New Roman",
            "fontSize": 12,
            "lineSpacing": 1.5,
            "firstLineIndent": 2,
            "alignment": "justify"
        },
        "heading1": {"chineseFontName": "黑体", "fontSize": 16, "bold": True, "alignment": "center"},
        "heading2": {"chineseFontName": "黑体", "fontSize": 14, "bold": True},
        "heading3": {"chineseFontName": "黑体", "fontSize": 13, "bold": True},
        "headingFallback": {"strategy": "inherit_parent"}
    }

    target_apply = apply_document_layout(target_task_id, json.dumps(style_config))
    print(f"目标文档排版: {json.dumps(target_apply, ensure_ascii=False, indent=2)}")

    # ============================================================
    # Step 5: export_document_to_format - 导出
    # ============================================================
    print("\n" + "=" * 60)
    print("Step 5: export_document_to_format")
    print("=" * 60)

    output_path = r"D:\Claude Code\Project3\玩家信息管理系统分析报告_排版后.docx"
    target_export = export_document_to_format(target_task_id, "docx", output_path)
    print(f"导出结果: {json.dumps(target_export, ensure_ascii=False, indent=2)}")

    # ============================================================
    # Step 6: query_task_status - 查询状态
    # ============================================================
    print("\n" + "=" * 60)
    print("Step 6: query_task_status")
    print("=" * 60)

    ref_status = query_task_status(ref_task_id)
    print(f"参考文档状态: {json.dumps(ref_status, ensure_ascii=False, indent=2)}")

    target_status = query_task_status(target_task_id)
    print(f"目标文档状态: {json.dumps(target_status, ensure_ascii=False, indent=2)}")

    print("\n" + "=" * 60)
    print("排版完成！")
    print(f"输出文件: {output_path}")
    print("=" * 60)

if __name__ == "__main__":
    main()
