#!/usr/bin/env python3
"""
大模型控制器：交互式菜单手动选择处理提示词
提供友好的用户界面，查看和处理各阶段提示词
"""

import os
import sys
import subprocess
from pathlib import Path
from datetime import datetime
from typing import Optional

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

from qiegecore_llm_service import LLMService


class LLMController:
    """大模型控制器 - 交互式菜单"""
    
    def __init__(self):
        """初始化控制器"""
        self.service = LLMService()
        self.running = True
    
    def clear_screen(self):
        """清屏"""
        os.system('cls' if os.name == 'nt' else 'clear')
    
    def print_header(self, title: str):
        """打印标题"""
        print("\n" + "="*60)
        print(f"       {title}")
        print("="*60 + "\n")
    
    def wait_for_key(self):
        """等待用户按键"""
        input("\n按回车键继续...")
    
    def show_main_menu(self):
        """显示主菜单"""
        self.clear_screen()
        self.print_header("qiegecore 大模型控制面板")
        
        # 扫描待处理提示词
        pending = self.service.scan_pending_prompts()
        
        print("待处理提示词统计:")
        print(f"  阶段A (文本补全): {len(pending['stage_a'])} 个")
        print(f"  阶段B (语义判别): {len(pending['stage_b'])} 个")
        print(f"  阶段C (兜底修复): {len(pending['stage_c'])} 个")
        
        print("\n处理统计:")
        stats = self.service.get_stats()
        print(f"  已处理阶段A: {stats['stage_a']} 个")
        print(f"  已处理阶段B: {stats['stage_b']} 个")
        print(f"  已处理阶段C: {stats['stage_c']} 个")
        print(f"  错误次数: {stats['errors']} 次")
        
        print("\n" + "-"*60)
        print("\n[1] 查看并处理阶段A提示词")
        print("[2] 查看并处理阶段B提示词")
        print("[3] 查看并处理阶段C提示词")
        print("[4] 批量处理所有待处理提示词")
        print("[5] 查看处理历史")
        print("[6] 检查API配置")
        print("[7] 启动解析监控")
        print("[8] 启动提示词生成器")
        print("[9] 启动规则执行器")
        print("[10] 启动可视化器")
        print("[11] 一键启动基础服务")
        print("[12] 查看可视化结果")
        print("[0] 退出")
        
        return input("\n请选择操作: ").strip()
    
    def show_stage_menu(self, stage: str, stage_name: str):
        """显示阶段菜单
        
        Args:
            stage: 阶段标识 ('stage_a', 'stage_b', 'stage_c')
            stage_name: 阶段显示名称
        """
        while True:
            self.clear_screen()
            self.print_header(f"阶段{stage.split('_')[1].upper()} - {stage_name}")
            
            # 获取待处理列表
            pending = self.service.scan_pending_prompts()
            files = pending[stage]
            
            if not files:
                print("暂无待处理的提示词文件。\n")
                self.wait_for_key()
                return
            
            # 显示文件列表
            for idx, file_info in enumerate(files, 1):
                print(f"[{idx}] {file_info['name']}")
                mtime_str = datetime.fromtimestamp(file_info['mtime']).strftime("%Y-%m-%d %H:%M:%S")
                size_kb = file_info['size'] / 1024
                print(f"    创建时间: {mtime_str}")
                print(f"    大小: {size_kb:.1f} KB")
                print()
            
            print("-"*60)
            print(f"\n[A] 处理所有 ({len(files)}个文件)")
            print("[B] 返回上级菜单")
            
            choice = input("\n请选择要处理的提示词 (输入序号或A/B): ").strip().upper()
            
            if choice == 'B':
                return
            elif choice == 'A':
                # 批量处理
                self.batch_process_files(files, stage, stage_name)
                self.wait_for_key()
            elif choice.isdigit():
                idx = int(choice)
                if 1 <= idx <= len(files):
                    # 处理单个文件
                    file_info = files[idx - 1]
                    self.process_single_file(file_info, stage, stage_name)
                    self.wait_for_key()
                else:
                    print("\n无效的选择，请重新输入。")
                    self.wait_for_key()
            else:
                print("\n无效的选择，请重新输入。")
                self.wait_for_key()
    
    def process_single_file(self, file_info: dict, stage: str, stage_name: str):
        """处理单个文件"""
        print("\n" + "="*60)
        print(f"处理文件: {file_info['name']}")
        print("="*60)
        
        success, message = self.service.process_prompt(file_info['path'], stage)
        
        print("\n" + "-"*60)
        if success:
            print(f"✓ 处理成功")
            print(f"  {message}")
        else:
            print(f"✗ 处理失败")
            print(f"  {message}")
        print("-"*60)
    
    def batch_process_files(self, files: list, stage: str, stage_name: str):
        """批量处理文件"""
        print("\n" + "="*60)
        print(f"批量处理 {len(files)} 个文件")
        print("="*60 + "\n")
        
        success_count = 0
        error_count = 0
        
        for idx, file_info in enumerate(files, 1):
            print(f"\n[{idx}/{len(files)}] 处理: {file_info['name']}")
            print("-"*60)
            
            success, message = self.service.process_prompt(file_info['path'], stage)
            
            if success:
                print(f"✓ 成功: {message}")
                success_count += 1
            else:
                print(f"✗ 失败: {message}")
                error_count += 1
        
        print("\n" + "="*60)
        print(f"批量处理完成")
        print(f"  成功: {success_count} 个")
        print(f"  失败: {error_count} 个")
        print("="*60)
    
    def batch_process_all(self):
        """批量处理所有待处理提示词"""
        self.clear_screen()
        self.print_header("批量处理所有待处理提示词")
        
        pending = self.service.scan_pending_prompts()
        total = len(pending['stage_a']) + len(pending['stage_b']) + len(pending['stage_c'])
        
        if total == 0:
            print("暂无待处理的提示词文件。\n")
            self.wait_for_key()
            return
        
        print(f"即将处理:")
        print(f"  阶段A: {len(pending['stage_a'])} 个")
        print(f"  阶段B: {len(pending['stage_b'])} 个")
        print(f"  阶段C: {len(pending['stage_c'])} 个")
        print(f"  总计: {total} 个")
        
        confirm = input("\n确认要批量处理所有文件吗? (y/n): ").strip().lower()
        if confirm != 'y':
            print("\n已取消")
            self.wait_for_key()
            return
        
        print("\n" + "="*60)
        print("开始批量处理...")
        print("="*60 + "\n")
        
        total_success = 0
        total_error = 0
        
        # 处理阶段A
        if pending['stage_a']:
            print("\n>>> 处理阶段A (文本补全) <<<\n")
            for idx, file_info in enumerate(pending['stage_a'], 1):
                print(f"[{idx}/{len(pending['stage_a'])}] {file_info['name']}")
                success, message = self.service.process_prompt(file_info['path'], 'stage_a')
                if success:
                    print(f"  ✓ 成功")
                    total_success += 1
                else:
                    print(f"  ✗ 失败: {message}")
                    total_error += 1
        
        # 处理阶段B
        if pending['stage_b']:
            print("\n>>> 处理阶段B (语义判别) <<<\n")
            for idx, file_info in enumerate(pending['stage_b'], 1):
                print(f"[{idx}/{len(pending['stage_b'])}] {file_info['name']}")
                success, message = self.service.process_prompt(file_info['path'], 'stage_b')
                if success:
                    print(f"  ✓ 成功")
                    total_success += 1
                else:
                    print(f"  ✗ 失败: {message}")
                    total_error += 1
        
        # 处理阶段C
        if pending['stage_c']:
            print("\n>>> 处理阶段C (兜底修复) <<<\n")
            for idx, file_info in enumerate(pending['stage_c'], 1):
                print(f"[{idx}/{len(pending['stage_c'])}] {file_info['name']}")
                success, message = self.service.process_prompt(file_info['path'], 'stage_c')
                if success:
                    print(f"  ✓ 成功")
                    total_success += 1
                else:
                    print(f"  ✗ 失败: {message}")
                    total_error += 1
        
        print("\n" + "="*60)
        print(f"批量处理完成")
        print(f"  成功: {total_success} 个")
        print(f"  失败: {total_error} 个")
        print("="*60)
        
        self.wait_for_key()
    
    def show_history(self):
        """显示处理历史"""
        self.clear_screen()
        self.print_header("处理历史 (最近10条)")
        
        history = self.service.get_history(limit=10)
        
        if not history:
            print("暂无处理历史。\n")
            self.wait_for_key()
            return
        
        for idx, record in enumerate(history, 1):
            stage_name = {
                'stage_a': '阶段A',
                'stage_b': '阶段B',
                'stage_c': '阶段C'
            }.get(record['stage'], record['stage'])
            
            print(f"[{idx}] {stage_name} - {record['file']}")
            print(f"    时间: {record['time_str']}")
            print(f"    大小: {record['size'] / 1024:.1f} KB")
            print()
        
        self.wait_for_key()
    
    def check_api_config(self):
        """检查API配置"""
        self.clear_screen()
        self.print_header("API配置检查")
        
        ok, msg = self.service.check_api_config()
        
        if ok:
            print("✓ " + msg)
            print("\n当前配置:")
            try:
                import config
                print(f"  API Key: {config.QWEN_API_KEY[:10]}...{config.QWEN_API_KEY[-10:]}")
                print(f"  Base URL: {config.QWEN_API_BASE_URL}")
                print(f"  模型: {config.MODEL_NAME}")
                if hasattr(config, 'LLM_MAX_RETRIES'):
                    print(f"  最大重试次数: {config.LLM_MAX_RETRIES}")
                if hasattr(config, 'LLM_TIMEOUT'):
                    print(f"  超时时间: {config.LLM_TIMEOUT}秒")
            except Exception as e:
                print(f"  (无法读取配置详情: {e})")
        else:
            print("✗ " + msg)
            print("\n请检查以下配置:")
            print("  1. 确保config.py文件存在")
            print("  2. 设置QWEN_API_KEY")
            print("  3. 设置QWEN_API_BASE_URL")
            print("  4. 设置MODEL_NAME")
            print("\n参考config.example.py进行配置")
        
        self.wait_for_key()
    
    def run(self):
        """运行主循环"""
        while self.running:
            choice = self.show_main_menu()
            
            if choice == '1':
                self.show_stage_menu('stage_a', '文本补全')
            elif choice == '2':
                self.show_stage_menu('stage_b', '语义判别')
            elif choice == '3':
                self.show_stage_menu('stage_c', '兜底修复')
            elif choice == '4':
                self.batch_process_all()
            elif choice == '5':
                self.show_history()
            elif choice == '6':
                self.check_api_config()
            elif choice == '7':
                self.start_service("qiegecore_parse_monitor.py", "解析监控")
            elif choice == '8':
                self.start_service("qiegecore_prompt_generator.py", "提示词生成器")
            elif choice == '9':
                self.start_service("qiegecore_rule_executor.py", "规则执行器")
            elif choice == '10':
                self.start_service("qiegecore_visualizer.py", "可视化器")
            elif choice == '11':
                self.start_all_services()
            elif choice == '12':
                self.view_visualizations()
            elif choice == '0':
                self.clear_screen()
                print("\n感谢使用 qiegecore 大模型控制面板！\n")
                self.running = False
            else:
                print("\n无效的选择，请重新输入。")
                self.wait_for_key()

    def start_service(self, script: str, name: str):
        """启动单个基础服务"""
        self.clear_screen()
        self.print_header(f"启动{name}")
        try:
            if sys.platform == "win32":
                subprocess.Popen(["start", "cmd", "/k", sys.executable, script], shell=True)
                print(f"✓ 已在新窗口中启动{name}")
            else:
                subprocess.Popen([sys.executable, script])
                print(f"✓ 已启动{name}")
        except Exception as e:
            print(f"✗ 启动失败: {e}")
        self.wait_for_key()

    def view_visualizations(self):
        self.clear_screen()
        self.print_header("查看可视化结果")
        base = Path(__file__).parent / "qiegecore" / "11_visualizations"
        if not base.exists():
            print("未找到可视化目录")
            self.wait_for_key()
            return
        stages = [
            ("阶段A", ["ai_stage_a_before", "ai_stage_a_after", "ai_stage_a_compare"]),
            ("阶段B", ["ai_stage_b_before", "ai_stage_b_after", "ai_stage_b_compare"]),
            ("阶段C", ["ai_stage_c_before", "ai_stage_c_after", "ai_stage_c_compare"]),
        ]
        files = []
        for name, subs in stages:
            print(f"{name}:")
            for sub in subs:
                d = base / sub
                imgs = list(d.glob("*.png"))
                imgs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                fn = imgs[0].name if imgs else "(无)"
                print(f"  {sub}: {fn}")
                if imgs:
                    files.append(imgs[0])
            print()
        if not files:
            print("暂无可视化图片")
            self.wait_for_key()
            return
        print("-"*60)
        print("[1] 打开最新对比图")
        print("[2] 浏览阶段A目录")
        print("[3] 浏览阶段B目录")
        print("[4] 浏览阶段C目录")
        print("[B] 返回上级菜单")
        choice = input("\n请选择: ").strip().upper()
        if choice == 'B':
            return
        try:
            if choice == '1':
                candidates = []
                for sub in ["ai_stage_a_compare", "ai_stage_b_compare", "ai_stage_c_compare"]:
                    d = base / sub
                    imgs = list(d.glob("*.png"))
                    imgs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                    if imgs:
                        candidates.append(imgs[0])
                if not candidates:
                    print("未找到对比图")
                else:
                    target = sorted(candidates, key=lambda p: p.stat().st_mtime, reverse=True)[0]
                    if sys.platform == "win32":
                        os.startfile(str(target))
                    else:
                        subprocess.Popen(["xdg-open", str(target)])
                    print(f"已打开: {target.name}")
            elif choice in ['2', '3', '4']:
                idx = int(choice) - 2
                sub = ["ai_stage_a_compare", "ai_stage_b_compare", "ai_stage_c_compare"][idx]
                d = base / sub
                imgs = list(d.glob("*.png"))
                imgs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
                if not imgs:
                    print("该目录暂无图片")
                else:
                    target = imgs[0]
                    if sys.platform == "win32":
                        os.startfile(str(target))
                    else:
                        subprocess.Popen(["xdg-open", str(target)])
                    print(f"已打开: {target.name}")
            else:
                print("无效选择")
        except Exception as e:
            print(f"打开失败: {e}")
        self.wait_for_key()

    def start_all_services(self):
        """一键启动所有基础服务"""
        self.clear_screen()
        self.print_header("一键启动基础服务")
        try:
            if sys.platform == "win32":
                subprocess.Popen(["start", "cmd", "/k", sys.executable, "qiegecore_parse_monitor.py"], shell=True)
                subprocess.Popen(["start", "cmd", "/k", sys.executable, "qiegecore_prompt_generator.py"], shell=True)
                subprocess.Popen(["start", "cmd", "/k", sys.executable, "qiegecore_rule_executor.py"], shell=True)
                subprocess.Popen(["start", "cmd", "/k", sys.executable, "qiegecore_visualizer.py"], shell=True)
                print("✓ 已在新窗口中启动所有服务")
            else:
                subprocess.Popen([sys.executable, "qiegecore_parse_monitor.py"])
                subprocess.Popen([sys.executable, "qiegecore_prompt_generator.py"])
                subprocess.Popen([sys.executable, "qiegecore_rule_executor.py"])
                subprocess.Popen([sys.executable, "qiegecore_visualizer.py"])
                print("✓ 已启动所有服务")
        except Exception as e:
            print(f"✗ 启动失败: {e}")
        self.wait_for_key()


def main():
    """主函数"""
    try:
        controller = LLMController()
        controller.run()
    except KeyboardInterrupt:
        print("\n\n用户中断，退出程序。\n")
    except Exception as e:
        print(f"\n\n发生错误: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

