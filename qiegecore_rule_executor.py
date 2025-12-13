#!/usr/bin/env python3
"""
规则执行器：自动执行规则系统
监控阶段B结果，自动运行规则融合，输出chunk结果
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Set

sys.path.insert(0, str(Path(__file__).parent))

from qiegecore_rule_system import RuleSystem


class RuleExecutor:
    """规则执行器 - 自动执行规则融合"""
    
    def __init__(self,
                 merged_dir: str = "qiegecore/2_merged_results",
                 stage_b_results_dir: str = "qiegecore/6_stage_b_results",
                 output_dir: str = "qiegecore/9_rule_system_results",
                 interval: int = 10):
        
        self.merged_dir = Path(merged_dir)
        self.stage_b_results_dir = Path(stage_b_results_dir)
        self.output_dir = Path(output_dir)
        self.interval = interval
        
        # 确保输出目录存在
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_stage_b: Set[str] = set()
        
        print(f"规则执行器已启动 (qiegecore)")
        print(f"  输入: {self.stage_b_results_dir.absolute()}")
        print(f"  输出: {self.output_dir.absolute()}")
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
    
    def execute_rule_system(self, merged_file: Path, stage_b_file: Path) -> bool:
        """执行规则系统"""
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 执行规则系统")
            print(f"  合并数据: {merged_file.name}")
            print(f"  阶段B结果: {stage_b_file.name}")
            
            # 加载数据
            merged_data = self.load_json(merged_file)
            stage_b_result = self.load_json(stage_b_file)
            
            if not merged_data or not stage_b_result:
                return False
            
            # 运行规则系统
            print(f"  运行融合逻辑...")
            rule_system = RuleSystem(merged_data, stage_b_result)
            result = rule_system.run()
            
            # 生成输出文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = merged_file.stem.replace("_merged", "")
            output_filename = f"{base_name}_chunks_{timestamp}.json"
            output_path = self.output_dir / output_filename
            
            # 保存结果
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            
            chunk_count = len(result.get("chunks", []))
            print(f"  ✓ 规则系统执行完成: {chunk_count} 个chunks")
            print(f"  ✓ 保存到: {output_filename}")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 执行规则系统失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def check_and_execute(self):
        """检查并执行规则系统"""
        # 获取最新的阶段B结果
        latest_stage_b = self.get_latest_file(self.stage_b_results_dir)
        if not latest_stage_b or str(latest_stage_b) in self.processed_stage_b:
            return
        
        # 获取对应的合并数据
        latest_merged = self.get_latest_file(self.merged_dir)
        if not latest_merged:
            return
        
        # 执行规则系统
        if self.execute_rule_system(latest_merged, latest_stage_b):
            self.processed_stage_b.add(str(latest_stage_b))
    
    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 系统会自动检测新的阶段B结果并执行规则融合")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                self.check_and_execute()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n规则执行器已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="规则执行器 - 自动执行规则融合")
    parser.add_argument("--interval", type=int, default=10,
                        help="检查间隔（秒） (默认: 10)")
    
    args = parser.parse_args()
    
    executor = RuleExecutor(interval=args.interval)
    executor.run()


if __name__ == "__main__":
    main()

