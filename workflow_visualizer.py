#!/usr/bin/env python3
"""
实时可视化脚本 - 每10秒更新可视化输出，展示OCR结果、阶段一对比和阶段二分栏结果
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

import cv2
import numpy as np

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))


class WorkflowVisualizer:
    """工作流可视化器 - 实时生成各阶段的可视化结果"""

    def __init__(self,
                 ocr_dir: str = "workflow/2_ocr_results",
                 stage1_dir: str = "workflow/4_stage1_results",
                 stage2_dir: str = "workflow/6_stage2_results",
                 output_dir: str = "workflow/7_visualizations",
                 interval: int = 10):
        """
        初始化可视化器
        
        Args:
            ocr_dir: OCR结果目录
            stage1_dir: 阶段一结果目录
            stage2_dir: 阶段二结果目录
            output_dir: 可视化输出目录
            interval: 更新间隔（秒），默认10秒
        """
        self.ocr_dir = Path(ocr_dir)
        self.stage1_dir = Path(stage1_dir)
        self.stage2_dir = Path(stage2_dir)
        self.output_dir = Path(output_dir)
        self.interval = interval
        
        # 确保目录存在
        for dir_path in [self.ocr_dir, self.stage1_dir, self.stage2_dir, self.output_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_ocr = set()
        self.processed_stage1 = set()
        self.processed_stage2 = set()
        
        print(f"可视化器已启动")
        print(f"  OCR结果目录: {self.ocr_dir.absolute()}")
        print(f"  阶段一目录: {self.stage1_dir.absolute()}")
        print(f"  阶段二目录: {self.stage2_dir.absolute()}")
        print(f"  输出目录: {self.output_dir.absolute()}")
        print(f"  更新间隔: {self.interval}秒")
        print("-" * 60)

    def get_latest_file(self, directory: Path, pattern: str = "*.json") -> Optional[Path]:
        """获取目录中最新的JSON文件"""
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

    def load_image(self, image_path: str) -> Optional[np.ndarray]:
        """加载图片（支持中文路径）"""
        try:
            img = cv2.imread(image_path)
            if img is None:
                data = np.fromfile(image_path, dtype=np.uint8)
                img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            return img
        except Exception as e:
            print(f"  [ERROR] 无法加载图片: {image_path} - {e}")
            return None

    def visualize_ocr_results(self, ocr_data: Dict) -> bool:
        """
        可视化OCR结果：在原图上画出识别的文本框
        
        Args:
            ocr_data: OCR结果数据
        """
        try:
            image_path = ocr_data.get("image_meta", {}).get("path") or ocr_data.get("image_path")
            if not image_path:
                print("  ✗ 找不到图片路径")
                return False
            
            img = self.load_image(image_path)
            if img is None:
                return False
            
            vis = img.copy()
            
            # 绘制OCR文本框
            ocr_items = ocr_data.get("ocr_items", [])
            for item in ocr_items:
                box = np.array(item.get("box", []), dtype=int)
                if box.shape == (4, 2):
                    # 绘制文本框（蓝色）
                    cv2.polylines(vis, [box], True, (255, 200, 0), 2)
                    
                    # 绘制中心点
                    cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
                    cv2.circle(vis, (cx, cy), 3, (0, 200, 255), -1)
                    
                    # 显示文本
                    text = item.get("text", "")
                    if text:
                        # 使用简化显示，避免中文显示问题
                        cv2.putText(vis, text[:10], (cx+5, cy-5), 
                                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 200, 0), 1, cv2.LINE_AA)
            
            # 不显示竖线
            
            # 添加信息文本
            info_text = f"OCR: {len(ocr_items)} texts"
            cv2.putText(vis, info_text, (10, 30), 
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
            
            # 保存结果
            output_path = self.output_dir / "ocr_boxes.png"
            cv2.imwrite(str(output_path), vis)
            
            print(f"  [OK] OCR可视化已更新: {len(ocr_items)} 个文本块")
            return True
            
        except Exception as e:
            print(f"  [ERROR] OCR可视化失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def visualize_stage1_comparison(self, ocr_data: Dict, stage1_data: Dict) -> bool:
        """
        可视化阶段一对比：显示保留和删除的内容
        
        Args:
            ocr_data: OCR原始数据
            stage1_data: 阶段一处理结果
        """
        try:
            image_path = ocr_data.get("image_meta", {}).get("path") or ocr_data.get("image_path")
            if not image_path:
                return False
            
            img = self.load_image(image_path)
            if img is None:
                return False
            
            h, w = img.shape[:2]
            
            # 创建三个可视化图像
            vis_kept = img.copy()
            vis_removed = img.copy()
            vis_all = img.copy()
            
            # 获取阶段一结果
            kept_items = stage1_data.get("question_numbers", []) or stage1_data.get("kept_items", [])
            removed_items = stage1_data.get("removed_items", [])
            
            # 绘制保留的项（绿色）
            for item in kept_items:
                box = np.array(item.get("box", []), dtype=int)
                if box.shape == (4, 2):
                    cv2.polylines(vis_kept, [box], True, (0, 255, 0), 2)
                    cv2.polylines(vis_all, [box], True, (0, 255, 0), 2)
                    cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
                    cv2.circle(vis_kept, (cx, cy), 4, (0, 255, 0), -1)
                    cv2.circle(vis_all, (cx, cy), 4, (0, 255, 0), -1)
            
            # 绘制删除的项（红色叉）
            for item in removed_items:
                cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
                # 画叉号
                cv2.line(vis_removed, (cx-8, cy-8), (cx+8, cy+8), (0, 0, 255), 3)
                cv2.line(vis_removed, (cx-8, cy+8), (cx+8, cy-8), (0, 0, 255), 3)
                cv2.line(vis_all, (cx-8, cy-8), (cx+8, cy+8), (0, 0, 255), 3)
                cv2.line(vis_all, (cx-8, cy+8), (cx+8, cy-8), (0, 0, 255), 3)
            
            # 添加标题
            cv2.putText(vis_kept, f"Stage1: Kept ({len(kept_items)})", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
            cv2.putText(vis_removed, f"Stage1: Removed ({len(removed_items)})", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2, cv2.LINE_AA)
            cv2.putText(vis_all, f"Stage1: Kept={len(kept_items)}, Removed={len(removed_items)}", (10, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
            
            # 保存三张图
            cv2.imwrite(str(self.output_dir / "stage1_kept.png"), vis_kept)
            cv2.imwrite(str(self.output_dir / "stage1_removed.png"), vis_removed)
            cv2.imwrite(str(self.output_dir / "stage1_comparison.png"), vis_all)
            
            print(f"  [OK] 阶段一对比已更新: 保留 {len(kept_items)} 项, 删除 {len(removed_items)} 项")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 阶段一可视化失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def visualize_stage2_columns(self, ocr_data: Dict, stage2_data: Dict) -> bool:
        """
        可视化阶段二分栏结果：显示分栏边界和分割后的图片
        
        Args:
            ocr_data: OCR原始数据
            stage2_data: 阶段二分栏结果
        """
        try:
            image_path = ocr_data.get("image_meta", {}).get("path") or ocr_data.get("image_path")
            if not image_path:
                return False
            
            img = self.load_image(image_path)
            if img is None:
                return False
            
            h, w = img.shape[:2]
            vis = img.copy()
            
            # 获取分栏信息
            columns = stage2_data.get("columns", [])
            
            if not columns:
                print("  ⚠ 没有找到分栏信息")
                return False
            
            # 不显示竖线参考
            
            # 绘制栏边界（绿色粗线）
            for col in columns:
                idx = col.get("index", 0)
                x_left = int(col.get("x_left", 0))
                x_right = int(col.get("x_right", 0))
                
                # 画边界线
                cv2.line(vis, (x_left, 0), (x_left, h-1), (0, 255, 0), 3)
                cv2.line(vis, (x_right, 0), (x_right, h-1), (0, 255, 0), 3)
                
                # 添加栏标签
                cv2.putText(vis, f"Col {idx}", (x_left+10, 30),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 0), 2, cv2.LINE_AA)
                
                # 保存每个栏的分割图像
                x1 = max(0, x_left)
                x2 = min(w, x_right + 1)
                col_img = img[:, x1:x2]
                
                col_filename = f"stage2_column_{idx}.png"
                cv2.imwrite(str(self.output_dir / col_filename), col_img)
            
            # 添加总览信息
            info_text = f"Stage2: {len(columns)} columns detected"
            cv2.putText(vis, info_text, (10, h-20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
            
            # 保存栏边界可视化
            cv2.imwrite(str(self.output_dir / "stage2_columns.png"), vis)
            
            print(f"  [OK] 阶段二分栏已更新: {len(columns)} 个栏")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 阶段二可视化失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def update_visualizations(self):
        """更新所有可视化"""
        updated = False
        
        # 1. 检查OCR结果
        latest_ocr = self.get_latest_file(self.ocr_dir)
        if latest_ocr and str(latest_ocr) not in self.processed_ocr:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 发现新的OCR结果: {latest_ocr.name}")
            ocr_data = self.load_json(latest_ocr)
            if ocr_data:
                if self.visualize_ocr_results(ocr_data):
                    self.processed_ocr.add(str(latest_ocr))
                    updated = True
        
        # 2. 检查阶段一结果
        latest_stage1 = self.get_latest_file(self.stage1_dir)
        if latest_stage1 and str(latest_stage1) not in self.processed_stage1:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 发现新的阶段一结果: {latest_stage1.name}")
            stage1_data = self.load_json(latest_stage1)
            ocr_data = self.load_json(latest_ocr) if latest_ocr else None
            
            if stage1_data and ocr_data:
                if self.visualize_stage1_comparison(ocr_data, stage1_data):
                    self.processed_stage1.add(str(latest_stage1))
                    updated = True
        
        # 3. 检查阶段二结果
        latest_stage2 = self.get_latest_file(self.stage2_dir)
        if latest_stage2 and str(latest_stage2) not in self.processed_stage2:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 发现新的阶段二结果: {latest_stage2.name}")
            stage2_data = self.load_json(latest_stage2)
            ocr_data = self.load_json(latest_ocr) if latest_ocr else None
            
            if stage2_data and ocr_data:
                if self.visualize_stage2_columns(ocr_data, stage2_data):
                    self.processed_stage2.add(str(latest_stage2))
                    updated = True
        
        return updated

    def run(self):
        """运行可视化循环"""
        print(f"\n开始可视化监控...")
        print(f"提示: 将OCR结果放入 {self.ocr_dir}")
        print(f"      将阶段一结果放入 {self.stage1_dir}")
        print(f"      将阶段二结果放入 {self.stage2_dir}")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                self.update_visualizations()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n可视化监控已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="实时可视化脚本 - 每10秒更新可视化输出")
    parser.add_argument("--ocr-dir", default="workflow/2_ocr_results",
                        help="OCR结果目录 (默认: workflow/2_ocr_results)")
    parser.add_argument("--stage1-dir", default="workflow/4_stage1_results",
                        help="阶段一结果目录 (默认: workflow/4_stage1_results)")
    parser.add_argument("--stage2-dir", default="workflow/6_stage2_results",
                        help="阶段二结果目录 (默认: workflow/6_stage2_results)")
    parser.add_argument("--output-dir", default="workflow/7_visualizations",
                        help="可视化输出目录 (默认: workflow/7_visualizations)")
    parser.add_argument("--interval", type=int, default=10,
                        help="更新间隔（秒） (默认: 10)")
    
    args = parser.parse_args()
    
    visualizer = WorkflowVisualizer(
        ocr_dir=args.ocr_dir,
        stage1_dir=args.stage1_dir,
        stage2_dir=args.stage2_dir,
        output_dir=args.output_dir,
        interval=args.interval
    )
    
    visualizer.run()


if __name__ == "__main__":
    main()

