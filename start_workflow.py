#!/usr/bin/env python3
"""
一键启动脚本 - 同时启动OCR监控和可视化脚本
"""

import os
import sys
import time
import signal
import subprocess
from pathlib import Path
from threading import Thread


class WorkflowManager:
    """工作流管理器 - 管理多个子进程"""

    def __init__(self):
        self.processes = []
        self.running = True
        
    def start_process(self, script_name: str, args: list = None) -> subprocess.Popen:
        """启动子进程"""
        cmd = [sys.executable, script_name]
        if args:
            cmd.extend(args)
        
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
            print(f"✗ 启动 {script_name} 失败: {e}")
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
        print("="*60)
        print("工作流系统启动中...")
        print("="*60)
        
        # 检查脚本是否存在
        scripts = [
            ("workflow_ocr_monitor.py", "OCR监控"),
            ("workflow_visualizer.py", "可视化监控"),
            ("workflow_prompt_generator.py", "提示词生成器")
        ]
        
        for script, name in scripts:
            if not Path(script).exists():
                print(f"✗ 找不到脚本: {script}")
                print(f"  请确保文件存在于当前目录")
                return False
        
        print("\n正在启动服务...")
        
        # 启动OCR监控
        print("\n1. 启动OCR监控...")
        ocr_process = self.start_process("workflow_ocr_monitor.py")
        if ocr_process:
            self.processes.append(("OCR监控", ocr_process))
            ocr_thread = Thread(target=self.monitor_process, args=(ocr_process, "OCR监控"))
            ocr_thread.daemon = True
            ocr_thread.start()
            print("   ✓ OCR监控已启动")
        
        # 等待一下
        time.sleep(1)
        
        # 启动可视化监控
        print("\n2. 启动可视化监控...")
        viz_process = self.start_process("workflow_visualizer.py")
        if viz_process:
            self.processes.append(("可视化监控", viz_process))
            viz_thread = Thread(target=self.monitor_process, args=(viz_process, "可视化"))
            viz_thread.daemon = True
            viz_thread.start()
            print("   ✓ 可视化监控已启动")
        
        # 等待一下
        time.sleep(1)
        
        # 启动提示词生成器
        print("\n3. 启动提示词生成器...")
        prompt_process = self.start_process("workflow_prompt_generator.py")
        if prompt_process:
            self.processes.append(("提示词生成器", prompt_process))
            prompt_thread = Thread(target=self.monitor_process, args=(prompt_process, "提示词"))
            prompt_thread.daemon = True
            prompt_thread.start()
            print("   ✓ 提示词生成器已启动")
        
        if not self.processes:
            print("\n✗ 没有成功启动任何服务")
            return False
        
        print("\n" + "="*60)
        print("工作流系统已启动")
        print("="*60)
        print("\n服务列表:")
        for name, _ in self.processes:
            print(f"  • {name}")
        
        print("\n使用说明:")
        print("  1. 将考试答题卡图片放入: workflow/1_images/")
        print("  2. OCR监控会每1分钟自动识别新图片")
        print("  3. 提示词生成器会自动生成完整提示词:")
        print("     - 阶段一提示词: workflow/8_stage1_full_prompts/")
        print("     - 阶段二提示词: workflow/9_stage2_full_prompts/")
        print("  4. 复制提示词文件内容，粘贴到大模型AI")
        print("  5. 将大模型返回的JSON保存到:")
        print("     - 阶段一结果: workflow/4_stage1_results/")
        print("     - 阶段二结果: workflow/6_stage2_results/")
        print("  6. 可视化会每10秒自动更新")
        print("  7. 查看结果: workflow/7_visualizations/")
        print("\n按 Ctrl+C 停止所有服务")
        print("="*60 + "\n")
        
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
        print("="*60)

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


class SimpleWorkflowManager:
    """简单的工作流管理器（Windows兼容版本）"""
    
    def __init__(self):
        self.processes = []
        
    def run(self):
        """运行工作流"""
        print("="*60)
        print("工作流系统启动")
        print("="*60)
        
        # 检查脚本
        scripts = [
            "workflow_ocr_monitor.py",
            "workflow_visualizer.py"
        ]
        
        for script in scripts:
            if not Path(script).exists():
                print(f"✗ 找不到脚本: {script}")
                return
        
        print("\n将在新窗口中启动三个服务：")
        print("  1. OCR监控 (每1分钟扫描新图片)")
        print("  2. 可视化监控 (每10秒更新可视化)")
        print("  3. 提示词生成器 (自动生成完整提示词)")
        print("\n请分别在各窗口中按 Ctrl+C 停止服务")
        print("="*60 + "\n")
        
        # 在Windows上使用start命令打开新窗口
        if sys.platform == "win32":
            try:
                # 启动OCR监控
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "workflow_ocr_monitor.py"],
                    shell=True
                )
                time.sleep(1)
                
                # 启动可视化
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "workflow_visualizer.py"],
                    shell=True
                )
                time.sleep(1)
                
                # 启动提示词生成器
                subprocess.Popen(
                    ["start", "cmd", "/k", sys.executable, "workflow_prompt_generator.py"],
                    shell=True
                )
                
                print("✓ 已在新窗口中启动所有服务")
                print("\n使用说明:")
                print("  1. 将考试答题卡图片放入: workflow/1_images/")
                print("  2. OCR监控会自动识别新图片")
                print("  3. 提示词会自动生成到:")
                print("     - workflow/8_stage1_full_prompts/")
                print("     - workflow/9_stage2_full_prompts/")
                print("  4. 复制提示词文件内容，粘贴到大模型AI")
                print("  5. 将大模型返回的JSON保存到对应文件夹")
                print("  6. 查看可视化: workflow/7_visualizations/")
                
            except Exception as e:
                print(f"✗ 启动失败: {e}")
        else:
            # Linux/Mac 使用后台进程
            try:
                ocr_proc = subprocess.Popen([sys.executable, "workflow_ocr_monitor.py"])
                viz_proc = subprocess.Popen([sys.executable, "workflow_visualizer.py"])
                
                self.processes = [ocr_proc, viz_proc]
                
                print("✓ 已启动后台服务")
                print("\n按 Ctrl+C 停止所有服务\n")
                
                # 等待
                while True:
                    time.sleep(1)
                    
            except KeyboardInterrupt:
                print("\n\n正在停止服务...")
                for proc in self.processes:
                    proc.terminate()
                print("服务已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="一键启动工作流系统")
    parser.add_argument("--simple", action="store_true",
                        help="使用简单模式（新窗口启动，适用于Windows）")
    
    args = parser.parse_args()
    
    if args.simple or sys.platform == "win32":
        # Windows默认使用简单模式
        manager = SimpleWorkflowManager()
    else:
        # Linux/Mac使用完整模式
        manager = WorkflowManager()
    
    manager.run()


if __name__ == "__main__":
    main()

