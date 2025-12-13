#!/usr/bin/env python3
"""
OCR监控脚本 - 自动监控workflow/1_images文件夹中的新图片，每1分钟进行OCR识别
"""

import os
import sys
import json
import time
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Set

import cv2
import numpy as np

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from core.ocr import detect_all_text


class OCRMonitor:
    """OCR监控器 - 监控图片文件夹并自动进行OCR识别"""

    def __init__(self, 
                 images_dir: str = "workflow/1_images",
                 output_dir: str = "workflow/2_ocr_results",
                 interval: int = 60):
        """
        初始化OCR监控器
        
        Args:
            images_dir: 图片输入目录
            output_dir: OCR结果输出目录
            interval: 扫描间隔（秒），默认60秒
        """
        self.images_dir = Path(images_dir)
        self.output_dir = Path(output_dir)
        self.interval = interval
        self.processed_files: Set[str] = set()
        
        # 确保目录存在
        self.images_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"OCR监控器已启动")
        print(f"  监控目录: {self.images_dir.absolute()}")
        print(f"  输出目录: {self.output_dir.absolute()}")
        print(f"  扫描间隔: {self.interval}秒")
        print(f"  支持格式: .jpg, .jpeg, .png, .bmp")
        print("-" * 60)

    def scan_new_images(self) -> List[Path]:
        """扫描新的图片文件"""
        new_images = []
        
        # 支持的图片格式
        image_extensions = {'.jpg', '.jpeg', '.png', '.bmp'}
        
        for file_path in self.images_dir.iterdir():
            if file_path.is_file() and file_path.suffix.lower() in image_extensions:
                file_key = str(file_path.absolute())
                if file_key not in self.processed_files:
                    new_images.append(file_path)
        
        return sorted(new_images)

    def process_image(self, image_path: Path) -> bool:
        """
        处理单张图片，进行OCR识别
        
        Args:
            image_path: 图片路径
            
        Returns:
            是否成功处理
        """
        try:
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 开始处理: {image_path.name}")
            
            # 读取图片
            img = cv2.imread(str(image_path))
            if img is None:
                # 尝试使用numpy读取（支持中文路径）
                try:
                    data = np.fromfile(str(image_path), dtype=np.uint8)
                    img = cv2.imdecode(data, cv2.IMREAD_COLOR)
                except Exception:
                    img = None
            
            if img is None:
                print(f"  [ERROR] 无法读取图片: {image_path}")
                return False
            
            h, w = img.shape[:2]
            print(f"  图片尺寸: {w}x{h}")
            
            # 运行OCR（使用detect_all_text，不缩放）
            print(f"  正在进行OCR识别...")
            ocr_results = detect_all_text(
                str(image_path),
                lang="ch",
                target_short_side=0  # 不缩放，使用原始尺寸
            )
            
            # 转换为统一格式
            ocr_items = []
            for item in ocr_results:
                box_arr = np.array(item['box'], dtype=float)
                cx = float(np.mean(box_arr[:, 0]))
                cy = float(np.mean(box_arr[:, 1]))
                ocr_items.append({
                    "text": item['text'],
                    "box": item['box'],
                    "cx": float(round(cx, 2)),
                    "cy": float(round(cy, 2)),
                    "confidence": item['score']
                })
            
            print(f"  [OK] OCR完成，识别到 {len(ocr_items)} 个文本块")
            
            # 不需要检测竖线
            vertical_lines = []
            
            # 准备输出数据
            output_data = {
                "image_path": str(image_path.absolute()),
                "image_name": image_path.name,
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "image_meta": {
                    "width": int(w),
                    "height": int(h),
                    "path": str(image_path.absolute())
                },
                "ocr_items": ocr_items,
                "vertical_lines": vertical_lines
            }
            
            # 保存结果
            output_filename = image_path.stem + "_ocr_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json"
            output_path = self.output_dir / output_filename
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            
            print(f"  [OK] 结果已保存: {output_filename}")
            
            # 标记为已处理
            self.processed_files.add(str(image_path.absolute()))
            
            return True
            
        except Exception as e:
            print(f"  [ERROR] 处理失败: {e}")
            import traceback
            traceback.print_exc()
            return False

    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 将图片放入 {self.images_dir} 目录中")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                # 扫描新图片
                new_images = self.scan_new_images()
                
                if new_images:
                    print(f"\n发现 {len(new_images)} 张新图片")
                    for image_path in new_images:
                        self.process_image(image_path)
                
                # 等待下一次扫描
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n监控已停止")
            print(f"总共处理了 {len(self.processed_files)} 张图片")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="OCR监控脚本 - 自动识别图片文件夹中的新图片")
    parser.add_argument("--images-dir", default="workflow/1_images", 
                        help="图片输入目录 (默认: workflow/1_images)")
    parser.add_argument("--output-dir", default="workflow/2_ocr_results",
                        help="OCR结果输出目录 (默认: workflow/2_ocr_results)")
    parser.add_argument("--interval", type=int, default=60,
                        help="扫描间隔（秒） (默认: 60)")
    
    args = parser.parse_args()
    
    monitor = OCRMonitor(
        images_dir=args.images_dir,
        output_dir=args.output_dir,
        interval=args.interval
    )
    
    monitor.run()


if __name__ == "__main__":
    main()

