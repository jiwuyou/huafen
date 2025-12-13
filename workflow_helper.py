#!/usr/bin/env python3
"""
工作流助手脚本 - 辅助用户手动处理阶段一和阶段二
自动生成完整提示词并复制到剪贴板
"""

import os
import sys
import json
from pathlib import Path
from typing import Optional, Dict

try:
    import pyperclip
    CLIPBOARD_AVAILABLE = True
except ImportError:
    CLIPBOARD_AVAILABLE = False
    print("提示: 安装 pyperclip 可以自动复制到剪贴板: pip install pyperclip")


class WorkflowHelper:
    """工作流助手 - 简化手动操作"""

    def __init__(self):
        self.ocr_dir = Path("workflow/2_ocr_results")
        self.stage1_prompts_dir = Path("workflow/3_stage1_prompts")
        self.stage1_results_dir = Path("workflow/4_stage1_results")
        self.stage2_prompts_dir = Path("workflow/5_stage2_prompts")
        self.stage2_results_dir = Path("workflow/6_stage2_results")
        
        # 确保目录存在
        for dir_path in [self.ocr_dir, self.stage1_prompts_dir, self.stage1_results_dir,
                          self.stage2_prompts_dir, self.stage2_results_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def get_latest_file(self, directory: Path, pattern: str = "*.json") -> Optional[Path]:
        """获取目录中最新的文件"""
        files = list(directory.glob(pattern))
        if not files:
            return None
        return max(files, key=lambda p: p.stat().st_mtime)

    def load_json(self, file_path: Path) -> Optional[Dict]:
        """加载JSON文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            print(f"✗ 无法加载JSON: {file_path} - {e}")
            return None

    def load_template(self, template_path: Path) -> Optional[str]:
        """加载提示词模板"""
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"✗ 无法加载模板: {template_path} - {e}")
            return None

    def copy_to_clipboard(self, text: str) -> bool:
        """复制文本到剪贴板"""
        if not CLIPBOARD_AVAILABLE:
            return False
        try:
            pyperclip.copy(text)
            return True
        except Exception:
            return False

    def prepare_stage1_prompt(self) -> Optional[str]:
        """准备阶段一的完整提示词"""
        print("\n" + "="*60)
        print("阶段一：清洗OCR结果")
        print("="*60)
        
        # 获取最新的OCR结果
        latest_ocr = self.get_latest_file(self.ocr_dir)
        if not latest_ocr:
            print("✗ 未找到OCR结果文件")
            print(f"  请先运行 workflow_ocr_monitor.py 或将OCR结果放入:")
            print(f"  {self.ocr_dir.absolute()}")
            return None
        
        print(f"✓ 找到OCR结果: {latest_ocr.name}")
        
        # 加载OCR数据
        ocr_data = self.load_json(latest_ocr)
        if not ocr_data:
            return None
        
        print(f"  - 识别到 {len(ocr_data.get('ocr_items', []))} 个文本块")
        print(f"  - 检测到 {len(ocr_data.get('vertical_lines', []))} 条竖线")
        
        # 加载提示词模板
        template_path = self.stage1_prompts_dir / "prompt_template.txt"
        template = self.load_template(template_path)
        if not template:
            print("✗ 未找到阶段一提示词模板")
            print(f"  请确保文件存在: {template_path}")
            return None
        
        print(f"✓ 加载提示词模板")
        
        # 替换模板中的占位符
        ocr_data_json = json.dumps(ocr_data, ensure_ascii=False, indent=2)
        full_prompt = template.replace("{ocr_data}", ocr_data_json)
        
        return full_prompt

    def prepare_stage2_prompt(self) -> Optional[str]:
        """准备阶段二的完整提示词"""
        print("\n" + "="*60)
        print("阶段二：分栏处理")
        print("="*60)
        
        # 获取最新的OCR结果
        latest_ocr = self.get_latest_file(self.ocr_dir)
        if not latest_ocr:
            print("✗ 未找到OCR结果文件")
            return None
        
        # 获取最新的阶段一结果
        latest_stage1 = self.get_latest_file(self.stage1_results_dir)
        if not latest_stage1:
            print("✗ 未找到阶段一结果文件")
            print(f"  请先完成阶段一处理，并将结果保存到:")
            print(f"  {self.stage1_results_dir.absolute()}")
            return None
        
        print(f"✓ 找到OCR结果: {latest_ocr.name}")
        print(f"✓ 找到阶段一结果: {latest_stage1.name}")
        
        # 加载数据
        ocr_data = self.load_json(latest_ocr)
        stage1_data = self.load_json(latest_stage1)
        
        if not ocr_data or not stage1_data:
            return None
        
        kept_items = stage1_data.get("kept_items", [])
        print(f"  - 保留了 {len(kept_items)} 项内容")
        
        # 准备阶段二输入数据
        stage2_input = {
            "image_meta": ocr_data.get("image_meta", {}),
            "cleaned_items": kept_items,
            "vertical_lines": ocr_data.get("vertical_lines", [])
        }
        
        # 加载提示词模板
        template_path = self.stage2_prompts_dir / "prompt_template.txt"
        template = self.load_template(template_path)
        if not template:
            print("✗ 未找到阶段二提示词模板")
            print(f"  请确保文件存在: {template_path}")
            return None
        
        print(f"✓ 加载提示词模板")
        
        # 替换模板中的占位符
        stage2_input_json = json.dumps(stage2_input, ensure_ascii=False, indent=2)
        full_prompt = template.replace("{stage1_data}", stage2_input_json)
        
        return full_prompt

    def save_to_file(self, content: str, filename: str):
        """保存内容到文件"""
        try:
            output_path = Path(filename)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ 已保存到文件: {output_path}")
        except Exception as e:
            print(f"✗ 保存失败: {e}")

    def show_instructions(self, stage: int):
        """显示操作说明"""
        if stage == 1:
            print("\n" + "-"*60)
            print("下一步操作:")
            print("1. 将上述提示词复制粘贴到大模型AI（如ChatGPT、Claude等）")
            print("2. 等待大模型返回JSON结果")
            print("3. 将返回的JSON保存到文件:")
            print(f"   {self.stage1_results_dir.absolute()}/result_xxx.json")
            print("4. 运行 workflow_helper.py --stage2 继续阶段二")
            print("-"*60)
        elif stage == 2:
            print("\n" + "-"*60)
            print("下一步操作:")
            print("1. 将上述提示词复制粘贴到大模型AI")
            print("2. 等待大模型返回JSON结果（包含栏边界信息）")
            print("3. 将返回的JSON保存到文件:")
            print(f"   {self.stage2_results_dir.absolute()}/result_xxx.json")
            print("4. 查看可视化结果:")
            print(f"   {Path('workflow/7_visualizations').absolute()}")
            print("-"*60)

    def run_stage1(self):
        """运行阶段一助手"""
        prompt = self.prepare_stage1_prompt()
        if not prompt:
            return
        
        # 保存到文件
        output_file = "stage1_prompt_output.txt"
        self.save_to_file(prompt, output_file)
        
        # 尝试复制到剪贴板
        if self.copy_to_clipboard(prompt):
            print("✓ 提示词已复制到剪贴板")
        else:
            print("⚠ 无法复制到剪贴板，请手动复制文件内容")
        
        # 显示说明
        self.show_instructions(stage=1)
        
        # 显示部分提示词预览
        print("\n提示词预览（前500字符）:")
        print("-"*60)
        print(prompt[:500] + "...")
        print("-"*60)

    def run_stage2(self):
        """运行阶段二助手"""
        prompt = self.prepare_stage2_prompt()
        if not prompt:
            return
        
        # 保存到文件
        output_file = "stage2_prompt_output.txt"
        self.save_to_file(prompt, output_file)
        
        # 尝试复制到剪贴板
        if self.copy_to_clipboard(prompt):
            print("✓ 提示词已复制到剪贴板")
        else:
            print("⚠ 无法复制到剪贴板，请手动复制文件内容")
        
        # 显示说明
        self.show_instructions(stage=2)
        
        # 显示部分提示词预览
        print("\n提示词预览（前500字符）:")
        print("-"*60)
        print(prompt[:500] + "...")
        print("-"*60)

    def show_status(self):
        """显示当前工作流状态"""
        print("\n" + "="*60)
        print("工作流状态")
        print("="*60)
        
        # 检查OCR结果
        ocr_files = list(self.ocr_dir.glob("*.json"))
        print(f"OCR结果: {len(ocr_files)} 个文件")
        if ocr_files:
            latest = max(ocr_files, key=lambda p: p.stat().st_mtime)
            print(f"  最新: {latest.name}")
        
        # 检查阶段一结果
        stage1_files = list(self.stage1_results_dir.glob("*.json"))
        print(f"阶段一结果: {len(stage1_files)} 个文件")
        if stage1_files:
            latest = max(stage1_files, key=lambda p: p.stat().st_mtime)
            print(f"  最新: {latest.name}")
        
        # 检查阶段二结果
        stage2_files = list(self.stage2_results_dir.glob("*.json"))
        print(f"阶段二结果: {len(stage2_files)} 个文件")
        if stage2_files:
            latest = max(stage2_files, key=lambda p: p.stat().st_mtime)
            print(f"  最新: {latest.name}")
        
        print("\n建议操作:")
        if not ocr_files:
            print("  1. 先运行 workflow_ocr_monitor.py 进行OCR识别")
        elif not stage1_files:
            print("  1. 运行 python workflow_helper.py --stage1")
        elif not stage2_files:
            print("  1. 运行 python workflow_helper.py --stage2")
        else:
            print("  所有阶段都已完成！")
            print("  查看可视化结果: workflow/7_visualizations/")
        
        print("="*60)


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="工作流助手 - 辅助手动处理阶段一和阶段二")
    parser.add_argument("--stage1", action="store_true",
                        help="生成阶段一提示词（清洗OCR结果）")
    parser.add_argument("--stage2", action="store_true",
                        help="生成阶段二提示词（分栏处理）")
    parser.add_argument("--status", action="store_true",
                        help="显示当前工作流状态")
    
    args = parser.parse_args()
    
    helper = WorkflowHelper()
    
    if args.stage1:
        helper.run_stage1()
    elif args.stage2:
        helper.run_stage2()
    elif args.status:
        helper.show_status()
    else:
        # 默认显示状态和帮助
        helper.show_status()
        print("\n使用说明:")
        print("  python workflow_helper.py --stage1   # 生成阶段一提示词")
        print("  python workflow_helper.py --stage2   # 生成阶段二提示词")
        print("  python workflow_helper.py --status   # 查看工作流状态")


if __name__ == "__main__":
    main()

