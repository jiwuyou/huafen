#!/usr/bin/env python3
"""
提示词生成器：自动生成三阶段完整提示词
监控各阶段输出，自动生成对应的完整提示词文件
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Set

sys.path.insert(0, str(Path(__file__).parent))


class PromptGenerator:
    """提示词生成器 - 三阶段自动生成"""
    
    def __init__(self,
                 merged_dir: str = "qiegecore/2_merged_results",
                 stage_a_results_dir: str = "qiegecore/4_stage_a_results",
                 stage_b_results_dir: str = "qiegecore/6_stage_b_results",
                 rule_system_results_dir: str = "qiegecore/9_rule_system_results",
                 stage_a_template: str = "qiegecore/3_stage_a_prompts/prompt_template.txt",
                 stage_b_template: str = "qiegecore/5_stage_b_prompts/prompt_template.txt",
                 stage_c_template: str = "qiegecore/7_stage_c_prompts/prompt_template.txt",
                 prompts_a_output: str = "qiegecore/12_full_prompts_a",
                 prompts_b_output: str = "qiegecore/13_full_prompts_b",
                 prompts_c_output: str = "qiegecore/14_full_prompts_c",
                 interval: int = 10):
        
        self.merged_dir = Path(merged_dir)
        self.stage_a_results_dir = Path(stage_a_results_dir)
        self.stage_b_results_dir = Path(stage_b_results_dir)
        self.rule_system_results_dir = Path(rule_system_results_dir)
        
        self.stage_a_template = Path(stage_a_template)
        self.stage_b_template = Path(stage_b_template)
        self.stage_c_template = Path(stage_c_template)
        
        self.prompts_a_output = Path(prompts_a_output)
        self.prompts_b_output = Path(prompts_b_output)
        self.prompts_c_output = Path(prompts_c_output)
        
        self.interval = interval
        
        # 确保输出目录存在
        for dir_path in [self.prompts_a_output, self.prompts_b_output, self.prompts_c_output]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_merged: Set[str] = set()
        self.processed_stage_a: Set[str] = set()
        self.processed_rule_system: Set[str] = set()
        
        print(f"提示词生成器已启动 (qiegecore)")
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
    
    def generate_stage_a_prompt(self, merged_file: Path) -> bool:
        """生成阶段A完整提示词"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成阶段A提示词")
            print(f"  输入: {merged_file.name}")
            
            # 加载合并数据
            merged_data = self.load_json(merged_file)
            if not merged_data:
                return False
            
            # 加载模板
            template = self.load_template(self.stage_a_template)
            if not template:
                return False
            
            # 替换占位符
            ocr_data_json = json.dumps(merged_data, ensure_ascii=False, indent=2)
            full_prompt = template.replace("{ocr_data}", ocr_data_json)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = merged_file.stem.replace("_merged", "")
            output_filename = f"{base_name}_stage_a_prompt_{timestamp}.txt"
            output_path = self.prompts_a_output / output_filename
            
            # 保存
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_prompt)
            
            print(f"  ✓ 阶段A提示词已生成: {output_filename}")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成阶段A提示词失败: {e}")
            return False
    
    def generate_stage_b_prompt(self, merged_file: Path, stage_a_file: Path) -> bool:
        """生成阶段B完整提示词"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成阶段B提示词")
            print(f"  输入: {stage_a_file.name}")
            
            # 加载阶段A结果
            stage_a_data = self.load_json(stage_a_file)
            if not stage_a_data:
                return False
            
            # 加载模板
            template = self.load_template(self.stage_b_template)
            if not template:
                return False
            
            # 替换占位符
            stage_a_json = json.dumps(stage_a_data, ensure_ascii=False, indent=2)
            full_prompt = template.replace("{stage_a_result}", stage_a_json)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = merged_file.stem.replace("_merged", "")
            output_filename = f"{base_name}_stage_b_prompt_{timestamp}.txt"
            output_path = self.prompts_b_output / output_filename
            
            # 保存
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_prompt)
            
            print(f"  ✓ 阶段B提示词已生成: {output_filename}")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成阶段B提示词失败: {e}")
            return False
    
    def generate_stage_c_prompt(self, rule_system_file: Path) -> bool:
        """生成阶段C完整提示词"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成阶段C提示词")
            print(f"  输入: {rule_system_file.name}")
            
            # 加载规则系统结果
            chunk_data = self.load_json(rule_system_file)
            if not chunk_data:
                return False
            
            # 加载模板
            template = self.load_template(self.stage_c_template)
            if not template:
                return False
            
            # 替换占位符
            chunk_json = json.dumps(chunk_data, ensure_ascii=False, indent=2)
            full_prompt = template.replace("{chunk_data}", chunk_json)
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = rule_system_file.stem.replace("_chunks", "")
            output_filename = f"{base_name}_stage_c_prompt_{timestamp}.txt"
            output_path = self.prompts_c_output / output_filename
            
            # 保存
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(full_prompt)
            
            print(f"  ✓ 阶段C提示词已生成: {output_filename}")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成阶段C提示词失败: {e}")
            return False
    
    def check_and_generate(self):
        """检查并生成提示词"""
        # 检查合并结果，生成阶段A提示词
        latest_merged = self.get_latest_file(self.merged_dir)
        if latest_merged and str(latest_merged) not in self.processed_merged:
            if self.generate_stage_a_prompt(latest_merged):
                self.processed_merged.add(str(latest_merged))
        
        # 检查阶段A结果，生成阶段B提示词
        latest_stage_a = self.get_latest_file(self.stage_a_results_dir)
        if latest_stage_a and str(latest_stage_a) not in self.processed_stage_a:
            if latest_merged and self.generate_stage_b_prompt(latest_merged, latest_stage_a):
                self.processed_stage_a.add(str(latest_stage_a))
        
        # 检查规则系统结果，生成阶段C提示词
        latest_rule = self.get_latest_file(self.rule_system_results_dir)
        if latest_rule and str(latest_rule) not in self.processed_rule_system:
            if self.generate_stage_c_prompt(latest_rule):
                self.processed_rule_system.add(str(latest_rule))
    
    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 系统会自动检测新的结果文件并生成提示词")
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
    
    parser = argparse.ArgumentParser(description="提示词生成器 - 三阶段自动生成")
    parser.add_argument("--interval", type=int, default=10,
                        help="检查间隔（秒） (默认: 10)")
    
    args = parser.parse_args()
    
    generator = PromptGenerator(interval=args.interval)
    generator.run()


if __name__ == "__main__":
    main()

