#!/usr/bin/env python3
"""
可视化脚本：分层可视化OCR+横线+chunk+模板
监控各阶段结果，生成6层可视化图
"""

import os
import sys
import cv2
import json
import time
import numpy as np
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set, Optional

sys.path.insert(0, str(Path(__file__).parent))


class Visualizer:
    """可视化器 - 分层可视化"""
    
    def __init__(self,
                 images_dir: str = "qiegecore/1_images",
                 ocr_dir: str = "qiegecore/2_ocr_results",
                 layout_dir: str = "qiegecore/2_layout_results",
                 merged_dir: str = "qiegecore/2_merged_results",
                 stage_b_dir: str = "qiegecore/6_stage_b_results",
                 chunks_dir: str = "qiegecore/9_rule_system_results",
                 templates_dir: str = "qiegecore/10_final_templates",
                 output_dir: str = "qiegecore/11_visualizations",
                 interval: int = 10):
        
        self.images_dir = Path(images_dir)
        self.ocr_dir = Path(ocr_dir)
        self.layout_dir = Path(layout_dir)
        self.merged_dir = Path(merged_dir)
        self.stage_b_dir = Path(stage_b_dir)
        self.chunks_dir = Path(chunks_dir)
        self.templates_dir = Path(templates_dir)
        self.output_dir = Path(output_dir)
        self.interval = interval
        
        # 确保输出子目录存在
        for subdir in ['ocr_overlay', 'lines_overlay', 'merged_overlay',
                       'semantic_overlay', 'chunks_overlay', 'final_overlay']:
            (self.output_dir / subdir).mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_files: Set[str] = set()
        
        print(f"可视化器已启动 (qiegecore)")
        print(f"  输出: {self.output_dir.absolute()}")
        print(f"  检查间隔: {self.interval}秒")
        print("-" * 60)
    
    def get_latest_file(self, directory: Path, pattern: str = "*.json") -> Optional[Path]:
        """获取目录中最新的文件"""
        files = list(directory.glob(pattern))
        if not files:
            return None
        return max(files, key=lambda p: p.stat().st_mtime)
    
    def get_corresponding_image(self, json_file: Path) -> Optional[Path]:
        """根据JSON文件找到对应的图片"""
        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            src = None
            meta = data.get('image_meta') or {}
            src = meta.get('source') or meta.get('path')
            if src:
                candidate = self.images_dir / Path(src).name
                if candidate.exists():
                    return candidate
        except Exception:
            pass

        stem = json_file.stem
        for marker in ['_ocr_', '_layout_', '_merged_', '_chunks_', '_stage_a_', '_stage_b_', '_stage_c_']:
            idx = stem.find(marker)
            if idx != -1:
                stem = stem[:idx]
                break
        for ext in ['.jpg', '.jpeg', '.png', '.bmp']:
            img_path = self.images_dir / f"{stem}{ext}"
            if img_path.exists():
                return img_path
        return None
    
    def visualize_ocr(self, ocr_file: Path) -> bool:
        """Layer 1: OCR单独可视化"""
        try:
            img_path = self.get_corresponding_image(ocr_file)
            if not img_path:
                return False
            
            # 读取图片和OCR数据
            img = cv2.imread(str(img_path))
            with open(ocr_file, 'r', encoding='utf-8') as f:
                ocr_data = json.load(f)
            
            # 绘制OCR boxes
            vis = img.copy()
            for item in ocr_data.get("ocr_items", []):
                bbox = item.get("bbox", [])
                text = item.get("text", "")
                block_id = item.get("block_id")
                
                # 绘制蓝色框
                x1, y1, x2, y2 = map(int, bbox)
                cv2.rectangle(vis, (x1, y1), (x2, y2), (255, 0, 0), 2)
                cv2.putText(vis, f"{block_id}:{text[:5]}", (x1, y1-5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (255, 0, 0), 1)
            
            # 保存
            output_path = self.output_dir / "ocr_overlay" / f"{ocr_file.stem}_ocr_vis.png"
            cv2.imwrite(str(output_path), vis)
            print(f"    ✓ OCR可视化: {output_path.name}")
            return True
            
        except Exception as e:
            print(f"    [ERROR] OCR可视化失败: {e}")
            return False
    
    def visualize_lines(self, layout_file: Path) -> bool:
        """Layer 2: 横线单独可视化"""
        try:
            img_path = self.get_corresponding_image(layout_file)
            if not img_path:
                return False
            
            # 读取图片和横线数据
            img = cv2.imread(str(img_path))
            h, w = img.shape[:2]
            
            with open(layout_file, 'r', encoding='utf-8') as f:
                layout_data = json.load(f)
            
            # 绘制横线
            vis = img.copy()
            for line in layout_data.get("horizontal_lines", []):
                y_norm = line.get("y_norm_0_100", 0)
                x_left_norm = line.get("x_left_norm", 0)
                x_right_norm = line.get("x_right_norm", 100)
                line_id = line.get("line_id", "")
                
                # 转换到像素坐标
                y = int((y_norm / 100) * h)
                x1 = int((x_left_norm / 100) * w)
                x2 = int((x_right_norm / 100) * w)
                
                # 绘制红色线
                cv2.line(vis, (x1, y), (x2, y), (0, 0, 255), 2)
                cv2.putText(vis, f"{line_id}:{y_norm:.1f}", (x1, y-5),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
            
            # 保存
            output_path = self.output_dir / "lines_overlay" / f"{layout_file.stem}_lines_vis.png"
            cv2.imwrite(str(output_path), vis)
            print(f"    ✓ 横线可视化: {output_path.name}")
            return True
            
        except Exception as e:
            print(f"    [ERROR] 横线可视化失败: {e}")
            return False
    
    def visualize_merged(self, merged_file: Path) -> bool:
        """Layer 3: OCR+横线叠加可视化"""
        try:
            img_path = self.get_corresponding_image(merged_file)
            if not img_path:
                return False
            
            # 读取图片和合并数据
            img = cv2.imread(str(img_path))
            h, w = img.shape[:2]
            
            with open(merged_file, 'r', encoding='utf-8') as f:
                merged_data = json.load(f)
            
            # 绘制OCR + 横线
            vis = img.copy()
            
            # OCR boxes (蓝色)
            for item in merged_data.get("ocr_items", []):
                bbox = item.get("bbox", [])
                x1, y1, x2, y2 = map(int, bbox)
                cv2.rectangle(vis, (x1, y1), (x2, y2), (255, 0, 0), 1)
            
            # 横线 (红色)
            for line in merged_data.get("horizontal_lines", []):
                y_norm = line.get("y_norm_0_100", 0)
                x_left_norm = line.get("x_left_norm", 0)
                x_right_norm = line.get("x_right_norm", 100)
                
                y = int((y_norm / 100) * h)
                x1 = int((x_left_norm / 100) * w)
                x2 = int((x_right_norm / 100) * w)
                
                cv2.line(vis, (x1, y), (x2, y), (0, 0, 255), 2)
            
            # 保存
            output_path = self.output_dir / "merged_overlay" / f"{merged_file.stem}_merged_vis.png"
            cv2.imwrite(str(output_path), vis)
            print(f"    ✓ 合并可视化: {output_path.name}")
            return True
            
        except Exception as e:
            print(f"    [ERROR] 合并可视化失败: {e}")
            return False
    
    def visualize_chunks(self, chunks_file: Path) -> bool:
        """Layer 5: Chunk边界可视化"""
        try:
            img_path = self.get_corresponding_image(chunks_file)
            if not img_path:
                return False
            
            # 读取图片和chunks数据
            img = cv2.imread(str(img_path))
            h, w = img.shape[:2]
            
            with open(chunks_file, 'r', encoding='utf-8') as f:
                chunks_data = json.load(f)
            
            # 绘制chunk边界
            vis = img.copy()
            for chunk in chunks_data.get("chunks", []):
                region = chunk.get("region_norm_0_100", {})
                chunk_id = chunk.get("chunk_id", "")
                question_ids = chunk.get("question_ids", [])
                
                # 转换到像素坐标
                y_top = int((region.get("y_top", 0) / 100) * h)
                y_bottom = int((region.get("y_bottom", 100) / 100) * h)
                x_left = int((region.get("x_left", 0) / 100) * w)
                x_right = int((region.get("x_right", 100) / 100) * w)
                
                # 绘制绿色矩形
                cv2.rectangle(vis, (x_left, y_top), (x_right, y_bottom), (0, 255, 0), 2)
                label = f"{chunk_id}:Q{','.join(question_ids)}"
                cv2.putText(vis, label, (x_left+5, y_top+20),
                           cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
            
            # 保存
            output_path = self.output_dir / "chunks_overlay" / f"{chunks_file.stem}_chunks_vis.png"
            cv2.imwrite(str(output_path), vis)
            print(f"    ✓ Chunk可视化: {output_path.name}")
            return True
            
        except Exception as e:
            print(f"    [ERROR] Chunk可视化失败: {e}")
            return False
    
    def check_and_visualize(self):
        """检查并生成可视化"""
        # Layer 1: OCR
        latest_ocr = self.get_latest_file(self.ocr_dir)
        if latest_ocr and str(latest_ocr) not in self.processed_files:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 生成可视化")
            if self.visualize_ocr(latest_ocr):
                self.processed_files.add(str(latest_ocr))
        
        # Layer 2: 横线
        latest_layout = self.get_latest_file(self.layout_dir)
        if latest_layout and str(latest_layout) not in self.processed_files:
            if self.visualize_lines(latest_layout):
                self.processed_files.add(str(latest_layout))
        
        # Layer 3: 合并
        latest_merged = self.get_latest_file(self.merged_dir)
        if latest_merged and str(latest_merged) not in self.processed_files:
            if self.visualize_merged(latest_merged):
                self.processed_files.add(str(latest_merged))
        
        # Layer 5: Chunks
        latest_chunks = self.get_latest_file(self.chunks_dir)
        if latest_chunks and str(latest_chunks) not in self.processed_files:
            if self.visualize_chunks(latest_chunks):
                self.processed_files.add(str(latest_chunks))
    
    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 系统会自动生成各阶段的可视化图")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                self.check_and_visualize()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n可视化器已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="可视化器 - 分层可视化")
    parser.add_argument("--interval", type=int, default=10,
                        help="检查间隔（秒） (默认: 10)")
    
    args = parser.parse_args()
    
    visualizer = Visualizer(interval=args.interval)
    visualizer.run()


if __name__ == "__main__":
    main()

