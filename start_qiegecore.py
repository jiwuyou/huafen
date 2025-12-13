#!/usr/bin/env python3
"""
一键启动脚本：同时启动所有qiegecore服务
包括：解析监控、提示词生成器、规则执行器、可视化器
"""

import os
import sys
import time
import signal
import subprocess
from pathlib import Path
from threading import Thread


class QiegecoreManager:
    """qiegecore工作流管理器"""
    
    def __init__(self):
        self.processes = []
        self.running = True
    
    def start_process(self, script_name: str, name: str) -> subprocess.Popen:
        """启动子进程"""
        cmd = [sys.executable, script_name]
        
        try:
            process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                bufsize=1,
                universal_newlines=True,
                encoding='utf-8',
                errors='replace'
            )
            return process
        except Exception as e:
            print(f"✗ 启动 {name} 失败: {e}")
            return None
    
    def monitor_process(self, process: subprocess.Popen, name: str):
        """监控进程输出"""
        try:
            for line in iter(process.stdout.readline, ''):
                if not self.running:
                    break
                if line:
                    print(f"[{name}] {line.rstrip()}")
        except Exception as e:
            if self.running:
                print(f"[{name}] 监控异常: {e}")
    
    def start_all(self):
        """启动所有服务"""
        print("="*70)
        print("qiegecore 空白题卡模板工作流系统启动中...")
        print("="*70)
        
        # 检查脚本是否存在
        scripts = [
            ("qiegecore_parse_monitor.py", "解析监控"),
            ("qiegecore_prompt_generator.py", "提示词生成器"),
            ("qiegecore_rule_executor.py", "规则执行器"),
            ("qiegecore_visualizer.py", "可视化器")
        ]
        
        for script, name in scripts:
            if not Path(script).exists():
                print(f"✗ 找不到脚本: {script}")
                return False
        
        print("\n正在启动服务...")
        
        # 启动解析监控
        print("\n1. 启动解析监控...")
        parse_proc = self.start_process("qiegecore_parse_monitor.py", "解析监控")
        if parse_proc:
            self.processes.append(("解析监控", parse_proc))
            parse_thread = Thread(target=self.monitor_process, args=(parse_proc, "解析监控"))
            parse_thread.daemon = True
            parse_thread.start()
            print("   ✓ 解析监控已启动")
        
        time.sleep(1)
        
        # 启动提示词生成器
        print("\n2. 启动提示词生成器...")
        prompt_proc = self.start_process("qiegecore_prompt_generator.py", "提示词生成器")
        if prompt_proc:
            self.processes.append(("提示词生成器", prompt_proc))
            prompt_thread = Thread(target=self.monitor_process, args=(prompt_proc, "提示词"))
            prompt_thread.daemon = True
            prompt_thread.start()
            print("   ✓ 提示词生成器已启动")
        
        time.sleep(1)
        
        # 启动规则执行器
        print("\n3. 启动规则执行器...")
        rule_proc = self.start_process("qiegecore_rule_executor.py", "规则执行器")
        if rule_proc:
            self.processes.append(("规则执行器", rule_proc))
            rule_thread = Thread(target=self.monitor_process, args=(rule_proc, "规则"))
            rule_thread.daemon = True
            rule_thread.start()
            print("   ✓ 规则执行器已启动")
        
        time.sleep(1)
        
        # 启动可视化器
        print("\n4. 启动可视化器...")
        viz_proc = self.start_process("qiegecore_visualizer.py", "可视化器")
        if viz_proc:
            self.processes.append(("可视化器", viz_proc))
            viz_thread = Thread(target=self.monitor_process, args=(viz_proc, "可视化"))
            viz_thread.daemon = True
            viz_thread.start()
            print("   ✓ 可视化器已启动")
        
        if not self.processes:
            print("\n✗ 没有成功启动任何服务")
            return False
        
        print("\n" + "="*70)
        print("qiegecore工作流系统已启动")
        print("="*70)
        print("\n服务列表:")
        for name, _ in self.processes:
            print(f"  • {name}")
        
        print("\n完整工作流程：")
        print("  1. 将试卷图片放入: qiegecore/1_images/")
        print("  2. 解析监控自动进行OCR识别和横线检测（三路输出）")
        print("     - 纯OCR: qiegecore/2_ocr_results/")
        print("     - 纯横线: qiegecore/2_layout_results/")
        print("     - 合并: qiegecore/2_merged_results/")
        print("  3. 系统自动生成阶段A提示词: qiegecore/12_full_prompts_a/")
        print("  4. 调用大模型处理提示词（两种方式）：")
        print("     方式1（推荐）: 运行大模型控制器")
        print("       python qiegecore_llm_controller.py")
        print("       或双击: 启动大模型控制器.bat")
        print("     方式2（传统）: 手动复制粘贴提示词到大模型")
        print("       保存JSON到: qiegecore/4_stage_a_results/")
        print("  5. 系统自动生成阶段B提示词: qiegecore/13_full_prompts_b/")
        print("  6. 使用大模型控制器或手动处理阶段B")
        print("       保存JSON到: qiegecore/6_stage_b_results/")
        print("  7. 规则执行器自动执行融合逻辑: qiegecore/9_rule_system_results/")
        print("  8. 系统自动生成阶段C提示词: qiegecore/14_full_prompts_c/")
        print("  9. (可选) 使用大模型控制器或手动处理阶段C")
        print("       保存JSON到: qiegecore/8_stage_c_results/")
        print("  10. 运行终结器生成最终模板: qiegecore/10_final_templates/")
        print("  11. 查看可视化结果: qiegecore/11_visualizations/")
        print("\n💡 提示: 使用大模型控制器可自动调用千问API，无需手动复制粘贴")
        print("   配置方法: 复制config.example.py为config.py，填入API密钥")
        print("\n按 Ctrl+C 停止所有服务")
        print("="*70 + "\n")
        
        return True
    
    def stop_all(self):
        """停止所有服务"""
        print("\n\n正在停止所有服务...")
        self.running = False
        
        for name, process in self.processes:
            try:
                print(f"  停止 {name}...")
                process.terminate()
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                print(f"  强制终止 {name}...")
                process.kill()
            except Exception as e:
                print(f"  停止 {name} 时出错: {e}")
        
        print("\n所有服务已停止")
        print("="*70)
    
    def run(self):
        """运行主循环"""
        if not self.start_all():
            return
        
        # 设置信号处理
        def signal_handler(sig, frame):
            self.stop_all()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        if hasattr(signal, 'SIGTERM'):
            signal.signal(signal.SIGTERM, signal_handler)
        
        # 等待进程
        try:
            while self.running:
                # 检查进程状态
                for name, process in self.processes:
                    if process.poll() is not None:
                        print(f"\n⚠ {name} 已退出 (exit code: {process.returncode})")
                
                time.sleep(1)
        except KeyboardInterrupt:
            pass
        finally:
            self.stop_all()


class SimpleQiegecoreManager:
    """简单的工作流管理器（Windows兼容版本）"""
    
    def run(self):
        """运行工作流"""
        print("="*70)
        print("qiegecore 空白题卡模板工作流系统启动")
        print("="*70)
        
        # 检查脚本
        scripts = [
            "qiegecore_parse_monitor.py",
            "qiegecore_prompt_generator.py",
            "qiegecore_rule_executor.py",
            "qiegecore_visualizer.py"
        ]
        
        for script in scripts:
            if not Path(script).exists():
                print(f"✗ 找不到脚本: {script}")
                return
        
        print("\n将在新窗口中启动四个服务：")
        print("  1. 解析监控 (OCR + 横线检测三路输出)")
        print("  2. 提示词生成器 (自动生成三阶段提示词)")
        print("  3. 规则执行器 (自动执行规则融合)")
        print("  4. 可视化器 (分层可视化)")
        print("\n请分别在各窗口中按 Ctrl+C 停止服务")
        print("="*70 + "\n")
        
        # 在Windows上使用start命令打开新窗口
        if sys.platform == "win32":
            try:
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "qiegecore_parse_monitor.py"],
                    shell=True
                )
                time.sleep(1)
                
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "qiegecore_prompt_generator.py"],
                    shell=True
                )
                time.sleep(1)
                
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "qiegecore_rule_executor.py"],
                    shell=True
                )
                time.sleep(1)
                
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "qiegecore_visualizer.py"],
                    shell=True
                )
                
                print("✓ 已在新窗口中启动所有服务")
                print("\n完整工作流程说明:")
                print("  1. 放入试卷图片到: qiegecore/1_images/")
                print("  2. 系统自动进行OCR和提示词生成")
                print("  3. 启动大模型控制器处理提示词:")
                print("     python qiegecore_llm_controller.py")
                print("     或双击: 启动大模型控制器.bat")
                print("  4. 查看详细说明: qiegecore/README.txt")
                print("\n💡 使用大模型控制器可自动调用千问API")
                print("   配置: 复制config.example.py为config.py，填入API密钥")
                
            except Exception as e:
                print(f"✗ 启动失败: {e}")
        else:
            print("Linux/Mac系统请使用默认模式")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="一键启动qiegecore工作流系统")
    parser.add_argument("--simple", action="store_true",
                        help="使用简单模式（新窗口启动，适用于Windows）")
    
    args = parser.parse_args()
    
    if args.simple or sys.platform == "win32":
        # Windows默认使用简单模式
        manager = SimpleQiegecoreManager()
    else:
        # Linux/Mac使用完整模式
        manager = QiegecoreManager()
    
    manager.run()


if __name__ == "__main__":
    main()

