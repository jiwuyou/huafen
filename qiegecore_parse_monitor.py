#!/usr/bin/env python3
"""
解析监控脚本：OCR + Layout 三路输出
监控qiegecore/1_images/目录，自动进行OCR识别和横线检测，输出三份独立JSON
"""

import os
import sys
import time
import json
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Set

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from core.ocr import PaddleOCREngine
from core.layout_lines import HorizontalLineDetector


class ParseMonitor:
    """解析监控器：OCR + Layout 三路输出"""
    
    def __init__(self,
                 images_dir: str = "qiegecore/1_images",
                 ocr_output_dir: str = "qiegecore/2_ocr_results",
                 layout_output_dir: str = "qiegecore/2_layout_results",
                 merged_output_dir: str = "qiegecore/2_merged_results",
                 interval: int = 60):
        """
        初始化解析监控器
        
        Args:
            images_dir: 图片输入目录
            ocr_output_dir: 纯OCR输出目录
            layout_output_dir: 纯横线检测输出目录
            merged_output_dir: 合并结果输出目录
            interval: 检查间隔（秒）
        """
        self.images_dir = Path(images_dir)
        self.ocr_output_dir = Path(ocr_output_dir)
        self.layout_output_dir = Path(layout_output_dir)
        self.merged_output_dir = Path(merged_output_dir)
        self.interval = interval
        
        # 确保目录存在
        for dir_path in [self.images_dir, self.ocr_output_dir, 
                          self.layout_output_dir, self.merged_output_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # 记录已处理的文件
        self.processed_images: Set[str] = set()
        
        # 初始化OCR引擎和横线检测器
        try:
            self.ocr_engine = PaddleOCREngine()
            self.line_detector = HorizontalLineDetector()
            print("✓ OCR引擎和横线检测器初始化成功")
        except Exception as e:
            print(f"✗ 初始化失败: {e}")
            raise
        
        print(f"\n解析监控器已启动 (qiegecore)")
        print(f"  图片输入: {self.images_dir.absolute()}")
        print(f"  OCR输出: {self.ocr_output_dir.absolute()}")
        print(f"  横线输出: {self.layout_output_dir.absolute()}")
        print(f"  合并输出: {self.merged_output_dir.absolute()}")
        print(f"  检查间隔: {self.interval}秒")
        print("-" * 60)
    
    def get_image_files(self) -> list:
        """获取图片目录中的所有图片文件"""
        extensions = ['.jpg', '.jpeg', '.png', '.bmp']
        files = []
        for ext in extensions:
            files.extend(self.images_dir.glob(f"*{ext}"))
            files.extend(self.images_dir.glob(f"*{ext.upper()}"))
        return sorted(files, key=lambda p: p.stat().st_mtime)
    
    def process_image(self, image_path: Path) -> bool:
        """
        处理单张图片：OCR + 横线检测 + 合并
        
        Args:
            image_path: 图片路径
        
        Returns:
            是否处理成功
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = image_path.stem
        
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 处理图片: {image_path.name}")
        
        try:
            # 读取图像
            import cv2
            img = cv2.imread(str(image_path))
            if img is None:
                print(f"  ✗ 无法读取图片")
                return False
            
            h, w = img.shape[:2]
            print(f"  图片尺寸: {w}x{h}")
            
            # ===== 路径1：纯OCR识别 =====
            print(f"  [1/3] OCR识别中...")
            ocr_result = self._run_ocr(img, str(image_path))
            if ocr_result:
                ocr_filename = f"{base_name}_ocr_{timestamp}.json"
                ocr_path = self.ocr_output_dir / ocr_filename
                with open(ocr_path, 'w', encoding='utf-8') as f:
                    json.dump(ocr_result, f, ensure_ascii=False, indent=2)
                print(f"      ✓ OCR完成: {len(ocr_result.get('ocr_items', []))} 个文本块")
                print(f"      ✓ 保存到: {ocr_filename}")
            else:
                print(f"      ✗ OCR失败")
                return False
            
            # ===== 路径2：纯横线检测 =====
            print(f"  [2/3] 横线检测中...")
            layout_result = self.line_detector.detect(img, str(image_path))
            if layout_result:
                layout_filename = f"{base_name}_layout_{timestamp}.json"
                layout_path = self.layout_output_dir / layout_filename
                with open(layout_path, 'w', encoding='utf-8') as f:
                    json.dump(layout_result, f, ensure_ascii=False, indent=2)
                print(f"      ✓ 横线检测完成: {len(layout_result.get('horizontal_lines', []))} 条横线")
                print(f"      ✓ 保存到: {layout_filename}")
            else:
                print(f"      ✗ 横线检测失败")
                return False
            
            # ===== 路径3：合并结果 =====
            print(f"  [3/3] 合并结果...")
            merged_result = self._merge_ocr_and_layout(ocr_result, layout_result)
            merged_filename = f"{base_name}_merged_{timestamp}.json"
            merged_path = self.merged_output_dir / merged_filename
            with open(merged_path, 'w', encoding='utf-8') as f:
                json.dump(merged_result, f, ensure_ascii=False, indent=2)
            print(f"      ✓ 合并完成")
            print(f"      ✓ 保存到: {merged_filename}")
            
            print(f"  ✓ 处理完成！")
            return True
            
        except Exception as e:
            print(f"  ✗ 处理失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def _run_ocr(self, img, image_path: str) -> Optional[Dict]:
        """运行OCR识别"""
        try:
            # 使用PaddleOCR进行识别
            results = self.ocr_engine.ocr(img)
            
            if not results or len(results) == 0:
                return None
            
            # 提取OCR items
            ocr_items = []
            block_id = 1
            
            lines = results[0] if isinstance(results, list) else []
            for item in lines:
                if len(item) < 2:
                    continue
                
                box = item[0]
                text_info = item[1]
                text = text_info[0] if isinstance(text_info, tuple) else str(text_info)
                confidence = text_info[1] if isinstance(text_info, tuple) and len(text_info) > 1 else 1.0
                
                # 计算bbox
                xs = [p[0] for p in box]
                ys = [p[1] for p in box]
                x_left, x_right = min(xs), max(xs)
                y_top, y_bottom = min(ys), max(ys)
                
                ocr_items.append({
                    "block_id": block_id,
                    "text": text,
                    "bbox": [x_left, y_top, x_right, y_bottom],
                    "confidence": float(confidence)
                })
                block_id += 1
            
            h, w = img.shape[:2]
            return {
                "image_meta": {
                    "width": w,
                    "height": h,
                    "source": Path(image_path).name
                },
                "ocr_items": ocr_items
            }
            
        except Exception as e:
            print(f"    OCR错误: {e}")
            return None
    
    def _merge_ocr_and_layout(self, ocr_result: Dict, layout_result: Dict) -> Dict:
        """
        合并OCR和横线检测结果
        
        Args:
            ocr_result: OCR结果
            layout_result: 横线检测结果
        
        Returns:
            合并后的结果（规则系统的唯一输入）
        """
        return {
            "image_meta": ocr_result.get("image_meta", {}),
            "ocr_items": ocr_result.get("ocr_items", []),
            "horizontal_lines": layout_result.get("horizontal_lines", [])
        }
    
    def check_and_process(self):
        """检查并处理新图片"""
        image_files = self.get_image_files()
        
        for image_path in image_files:
            if str(image_path) not in self.processed_images:
                success = self.process_image(image_path)
                if success:
                    self.processed_images.add(str(image_path))
    
    def run(self):
        """运行监控循环"""
        print(f"\n开始监控...")
        print(f"提示: 将试卷图片放入 {self.images_dir.absolute()}")
        print(f"      系统会自动进行OCR识别和横线检测")
        print(f"      结果分别保存到三个目录")
        print(f"按 Ctrl+C 停止监控\n")
        
        try:
            while True:
                self.check_and_process()
                time.sleep(self.interval)
                
        except KeyboardInterrupt:
            print("\n\n解析监控器已停止")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="解析监控器 - OCR + Layout 三路输出")
    parser.add_argument("--interval", type=int, default=60,
                        help="检查间隔（秒） (默认: 60)")
    
    args = parser.parse_args()
    
    monitor = ParseMonitor(interval=args.interval)
    monitor.run()


if __name__ == "__main__":
    main()

