"""使用从参考文档提取的样式配置重新排版目标文档"""
import sys
sys.stdout.reconfigure(encoding='utf-8')

import json
from src.mcp_server import (
    convert_document_to_docx,
    apply_document_layout,
    export_document_to_format,
    query_task_status,
)

def main():
    target_docx = r"D:\Claude Code\Project3\玩家信息管理系统分析报告Word整理版.docx"

    # 创建新任务
    print("Step 1: 创建新任务...")
    result = convert_document_to_docx(target_docx)
    if not result.get("success"):
        print(f"ERROR: {result}")
        return
    task_id = result["taskId"]
    print(f"任务ID: {task_id}")

    # 从参考文档提取的样式配置
    # 参考文档 = A4, 宋体正文12pt, 黑体标题16/15pt
    ref_style_config = {
        "body": {
            "chineseFontName": "宋体",
            "westernFontName": "Times New Roman",
            "fontSize": 12,
            "lineSpacing": 1.5,
            "firstLineIndent": 2,
            "alignment": "justify"
        },
        "heading1": {
            "chineseFontName": "黑体",
            "fontSize": 16,
            "bold": True,
            "alignment": "center"
        },
        "heading2": {
            "chineseFontName": "黑体",
            "fontSize": 15,
            "bold": True
        },
        "heading3": {
            "chineseFontName": "黑体",
            "fontSize": 14,
            "bold": True
        },
        "headingFallback": {
            "strategy": "inherit_parent"
        }
    }

    print("\nStep 2: 应用参考文档样式排版...")
    print(f"样式配置:\n{json.dumps(ref_style_config, ensure_ascii=False, indent=2)}")

    apply_result = apply_document_layout(task_id, json.dumps(ref_style_config))
    if not apply_result.get("success"):
        print(f"ERROR: {apply_result}")
        return
    print(f"排版结果: 共修改 {apply_result['totalChanges']} 处")
    print(f"操作详情: {json.dumps(apply_result['operations'], ensure_ascii=False, indent=2)}")

    # 导出
    print("\nStep 3: 导出最终文档...")
    output_path = r"D:\Claude Code\Project3\玩家信息管理系统分析报告_排版后.docx"
    export_result = export_document_to_format(task_id, "docx", output_path)
    if not export_result.get("success"):
        print(f"ERROR: {export_result}")
        return
    print(f"导出成功: {export_result['outputPath']}")

    # 确认状态
    print("\nStep 4: 确认任务状态...")
    status = query_task_status(task_id)
    print(f"状态: {status.get('status')}")
    print(f"产物: {json.dumps(status.get('artifacts', {}), ensure_ascii=False, indent=2)}")

    print("\n" + "=" * 60)
    print("排版完成！")
    print(f"输出文件: {output_path}")
    print("=" * 60)

if __name__ == "__main__":
    main()
