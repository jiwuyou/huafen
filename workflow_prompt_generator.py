#!/usr/bin/env python3
"""
提示词生成器 - 自动生成完整的大模型提示词
监控OCR结果和阶段一结果，自动生成对应的完整提示词
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Set

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))


class PromptGenerator:
    """提示词生成器 - 自动生成完整提示词"""

    def __init__(self,
                 ocr_dir: str = "workflow/2_ocr_results",
                 stage1_results_dir: str = "workflow/4_stage1_results",
                 stage1_prompt_template: str = "workflow/3_stage1_prompts/prompt_template.txt",
                 stage2_prompt_template: str = "workflow/5_stage2_prompts/prompt_template.txt",
                 stage1_full_output: str = "workflow/8_stage1_full_prompts",
                 stage2_full_output: str = "workflow/9_stage2_full_prompts",
                 interval: int = 10):
        """
        初始化提示词生成器
        """
        self.ocr_dir = Path(ocr_dir)
        self.stage1_results_dir = Path(stage1_results_dir)
        self.stage1_prompt_template = Path(stage1_prompt_template)
        self.stage2_prompt_template = Path(stage2_prompt_template)
        self.stage1_full_output = Path(stage1_full_output)
        self.stage2_full_output = Path(stage2_full_output)
        self.interval = interval
        
        # 确保目录存在
        for dir_path in [self.ocr_dir, self.stage1_results_dir, 
                          self.stage1_full_output, self.stage2_full_output]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_ocr: Set[str] = set()
        self.processed_stage1: Set[str] = set()
        
        print(f"提示词生成器已启动")
        print(f"  OCR结果目录: {self.ocr_dir.absolute()}")
        print(f"  阶段一结果目录: {self.stage1_results_dir.absolute()}")
        print(f"  阶段一完整提示词输出: {self.stage1_full_output.absolute()}")
        print(f"  阶段二完整提示词输出: {self.stage2_full_output.absolute()}")
        print(f"  检查间隔: {self.interval}秒")
        print("-" * 60)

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
            print(f"  [ERROR] 无法加载JSON: {file_path.name} - {e}")
            return None

    def load_template(self, template_path: Path) -> Optional[str]:
        """加载提示词模板"""
        try:
            with open(template_path, 'r', encoding='utf-8') as f:
                return f.read()
        except Exception as e:
            print(f"  [ERROR] 无法加载模板: {template_path} - {e}")
            return None

    def generate_stage1_full_prompt(self, ocr_file: Path) -> bool:
        """生成阶段一完整提示词"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成阶段一完整提示词")
            print(f"  OCR文件: {ocr_file.name}")
            
            # 加载OCR数据
            ocr_data = self.load_json(ocr_file)
            if not ocr_data:
                return False
            
            print(f"  OCR文本块: {len(ocr_data.get('ocr_items', []))} 个")
            
            # 加载提示词模板
            template = self.load_template(self.stage1_prompt_template)
            if not template:
                return False
            
            # 替换占位符
            ocr_data_json = json.dumps(ocr_data, ensure_ascii=False, indent=2)
            full_prompt = template.replace("{ocr_data}", ocr_data_json)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = ocr_file.stem.replace("_ocr", "")
            output_filename = f"{base_name}_stage1_prompt_{timestamp}.txt"
            output_path = self.stage1_full_output / output_filename
            
            # 保存完整提示词
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_prompt)
            
            print(f"  [OK] 阶段一完整提示词已生成: {output_filename}")
            print(f"  [提示] 复制文件内容粘贴到大模型AI")
            
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成阶段一提示词失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def generate_stage2_full_prompt(self, ocr_file: Path, stage1_file: Path) -> bool:
        """生成阶段二完整提示词"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成阶段二完整提示词")
            print(f"  OCR文件: {ocr_file.name}")
            print(f"  阶段一结果: {stage1_file.name}")
            
            # 加载OCR数据和阶段一结果
            ocr_data = self.load_json(ocr_file)
            stage1_data = self.load_json(stage1_file)
            
            if not ocr_data or not stage1_data:
                return False
            
            kept_items = stage1_data.get("kept_items", [])
            print(f"  保留项: {len(kept_items)} 个")
            
            # 准备阶段二输入数据
            stage2_input = {
                "image_meta": ocr_data.get("image_meta", {}),
                "cleaned_items": kept_items
            }
            
            # 加载提示词模板
            template = self.load_template(self.stage2_prompt_template)
            if not template:
                return False
            
            # 替换占位符
            stage2_input_json = json.dumps(stage2_input, ensure_ascii=False, indent=2)
            full_prompt = template.replace("{stage1_data}", stage2_input_json)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = ocr_file.stem.replace("_ocr", "")
            output_filename = f"{base_name}_stage2_prompt_{timestamp}.txt"
            output_path = self.stage2_full_output / output_filename
            
            # 保存完整提示词
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_prompt)
            
            print(f"  [OK] 阶段二完整提示词已生成: {output_filename}")
            print(f"  [提示] 复制文件内容粘贴到大模型AI")
            
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成阶段二提示词失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def check_and_generate(self):
        """检查并生成提示词"""
        # 检查OCR结果，生成阶段一提示词
        latest_ocr = self.get_latest_file(self.ocr_dir)
        if latest_ocr and str(latest_ocr) not in self.processed_ocr:
            if self.generate_stage1_full_prompt(latest_ocr):
                self.processed_ocr.add(str(latest_ocr))
        
        # 检查阶段一结果，生成阶段二提示词
        latest_stage1 = self.get_latest_file(self.stage1_results_dir)
        if latest_stage1 and str(latest_stage1) not in self.processed_stage1:
            # 找到对应的OCR文件
            if latest_ocr:
                if self.generate_stage2_full_prompt(latest_ocr, latest_stage1):
                    self.processed_stage1.add(str(latest_stage1))

    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 系统会自动检测新的OCR结果和阶段一结果")
        print(f"      并生成对应的完整提示词文件")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                self.check_and_generate()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n提示词生成器已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="提示词生成器 - 自动生成完整提示词")
    parser.add_argument("--interval", type=int, default=10,
                        help="检查间隔（秒） (默认: 10)")
    
    args = parser.parse_args()
    
    generator = PromptGenerator(interval=args.interval)
    generator.run()


if __name__ == "__main__":
    main()

