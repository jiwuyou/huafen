#!/usr/bin/env python3
"""
独立的横线检测模块
用于检测试卷图片中的水平横线，支持答题卡结构分析
"""

import cv2
import numpy as np
from typing import Dict, List, Optional
from pathlib import Path


class HorizontalLineDetector:
    """独立的横线检测引擎"""
    
    def __init__(self,
                 min_line_length_ratio: float = 0.3,
                 angle_tolerance: float = 5.0,
                 y_cluster_gap: int = 3,
                 morph_kernel_size: tuple = (50, 1),
                 adaptive_block_size: int = 45,
                 adaptive_C: int = 10,
                 denoms: Optional[List[int]] = None,
                 closing_kernel_width: int = 11,
                 min_len_ratio: float = 0.02,
                 max_thickness_ratio: float = 0.03,
                 min_width_height_ratio: float = 3.0):
        """
        初始化横线检测器
        
        Args:
            min_line_length_ratio: 最小线长占图宽比例（默认0.3）
            angle_tolerance: 角度容差，单位度（默认5°）
            y_cluster_gap: y坐标聚类合并阈值，单位px（默认3）
            morph_kernel_size: 形态学核大小 (width, height)
            adaptive_block_size: 自适应阈值窗口大小
            adaptive_C: 自适应阈值常量
            denoms: 多尺度核宽分母列表
            closing_kernel_width: 闭运算核宽度
            min_len_ratio: 最小线长占图宽比例（多尺度轮廓筛选）
            max_thickness_ratio: 最大线厚占图高比例
            min_width_height_ratio: 最小宽高比
        """
        self.min_line_length_ratio = min_line_length_ratio
        self.angle_tolerance = angle_tolerance
        self.y_cluster_gap = y_cluster_gap
        self.morph_kernel_size = morph_kernel_size
        self.adaptive_block_size = adaptive_block_size
        self.adaptive_C = adaptive_C
        self.denoms = denoms or [220, 180, 140, 110, 85, 65, 50, 38, 28, 22]
        self.closing_kernel_width = closing_kernel_width
        self.min_len_ratio = min_len_ratio
        self.max_thickness_ratio = max_thickness_ratio
        self.min_width_height_ratio = min_width_height_ratio
    
    def detect(self, img: np.ndarray, image_path: Optional[str] = None) -> Dict:
        """
        检测图像中的横线
        
        Args:
            img: 输入图像（BGR格式）
            image_path: 图像路径（可选，用于元信息）
        
        Returns:
            {
              "image_meta": {
                "width": 2160,
                "height": 3072,
                "source": "exam.jpg"
              },
              "horizontal_lines": [
                {
                  "line_id": "l1",
                  "y_norm_0_100": 42.2,
                  "x_left_norm": 5.1,
                  "x_right_norm": 95.3,
                  "confidence": 0.87,
                  "length_ratio": 0.90
                }
              ]
            }
        """
        if img is None or img.size == 0:
            raise ValueError("Invalid image input")
        
        h, w = img.shape[:2]
        
        # 1. 灰度化
        if len(img.shape) == 3:
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        else:
            gray = img.copy()
        
        # 2. 二值化与轻度去噪
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY_INV, self.adaptive_block_size, self.adaptive_C
        )
        binary = cv2.medianBlur(binary, 3)
        
        # 3. 多尺度提取水平结构并闭运算连通
        accum = np.zeros_like(binary)
        for d in self.denoms:
            kw = max(7, w // d)
            k = cv2.getStructuringElement(cv2.MORPH_RECT, (kw, 1))
            tmp = cv2.morphologyEx(binary, cv2.MORPH_OPEN, k)
            accum = cv2.bitwise_or(accum, tmp)
        close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (self.closing_kernel_width, 1))
        accum = cv2.morphologyEx(accum, cv2.MORPH_CLOSE, close_k)
        
        # 4. 轮廓筛选
        cnts, _ = cv2.findContours(accum, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detected_lines = []
        min_len_px = max(15, int(w * self.min_len_ratio))
        max_thickness_px = max(10, int(h * self.max_thickness_ratio))
        min_ratio = self.min_width_height_ratio
        for c in cnts:
            x, y, bw_w, bw_h = cv2.boundingRect(c)
            if bw_w < min_len_px:
                continue
            if bw_h > max_thickness_px:
                continue
            if (bw_w / float(max(bw_h, 1))) < min_ratio:
                continue
            y_mid = y + bw_h // 2
            x_left = x
            x_right = x + bw_w
            length = bw_w
            length_ratio = length / float(w)
            detected_lines.append({
                'y': float(y_mid),
                'x_left': float(x_left),
                'x_right': float(x_right),
                'length': float(length),
                'length_ratio': float(length_ratio)
            })
        
        # 6. 合并相近的线（y坐标聚类）
        merged_lines = self._merge_nearby_lines(detected_lines, w, h)
        
        # 7. 生成输出格式
        result = {
            "image_meta": {
                "width": w,
                "height": h,
                "source": Path(image_path).name if image_path else "unknown"
            },
            "horizontal_lines": []
        }
        
        for idx, line in enumerate(merged_lines):
            # 归一化坐标到 0-100
            y_norm = (line['y'] / h) * 100
            x_left_norm = (line['x_left'] / w) * 100
            x_right_norm = (line['x_right'] / w) * 100
            
            result["horizontal_lines"].append({
                "line_id": f"l{idx + 1}",
                "y_norm_0_100": round(y_norm, 2),
                "x_left_norm": round(x_left_norm, 2),
                "x_right_norm": round(x_right_norm, 2),
                "confidence": round(line['confidence'], 2),
                "length_ratio": round(line['length_ratio'], 2)
            })
        
        return result
    
    def _merge_nearby_lines(self, lines: List[Dict], img_width: int, img_height: int) -> List[Dict]:
        """
        合并y坐标相近的线段
        
        Args:
            lines: 检测到的线段列表
            img_width: 图像宽度
            img_height: 图像高度
        
        Returns:
            合并后的线段列表
        """
        if not lines:
            return []
        
        # 按y坐标排序
        sorted_lines = sorted(lines, key=lambda l: l['y'])
        
        merged = []
        current_cluster = [sorted_lines[0]]
        
        for i in range(1, len(sorted_lines)):
            line = sorted_lines[i]
            prev_line = current_cluster[-1]
            
            # 如果y坐标相近，加入当前簇
            if abs(line['y'] - prev_line['y']) <= self.y_cluster_gap:
                current_cluster.append(line)
            else:
                # 合并当前簇并开始新簇
                merged.append(self._merge_cluster(current_cluster))
                current_cluster = [line]
        
        # 合并最后一个簇
        if current_cluster:
            merged.append(self._merge_cluster(current_cluster))
        
        return merged
    
    def _merge_cluster(self, cluster: List[Dict]) -> Dict:
        """
        合并一个簇中的所有线段
        
        Args:
            cluster: 线段簇
        
        Returns:
            合并后的线段
        """
        if len(cluster) == 1:
            return {
                'y': cluster[0]['y'],
                'x_left': cluster[0]['x_left'],
                'x_right': cluster[0]['x_right'],
                'length': cluster[0]['length'],
                'length_ratio': cluster[0]['length_ratio'],
                'confidence': 1.0
            }
        
        # 计算平均y坐标
        y_avg = sum(l['y'] for l in cluster) / len(cluster)
        
        # 取最左和最右端点
        x_left = min(l['x_left'] for l in cluster)
        x_right = max(l['x_right'] for l in cluster)
        
        # 重新计算长度和比例
        length = x_right - x_left
        length_ratio = sum(l['length_ratio'] for l in cluster) / len(cluster)
        
        # 置信度基于簇大小（更多线段 = 更高置信度）
        confidence = min(1.0, len(cluster) / 5.0 + 0.5)
        
        return {
            'y': y_avg,
            'x_left': x_left,
            'x_right': x_right,
            'length': length,
            'length_ratio': length_ratio,
            'confidence': confidence
        }
    
    def detect_from_file(self, image_path: str) -> Dict:
        """
        从文件路径检测横线
        
        Args:
            image_path: 图像文件路径
        
        Returns:
            检测结果字典
        """
        img = cv2.imread(image_path)
        if img is None:
            raise ValueError(f"Cannot read image from {image_path}")
        
        return self.detect(img, image_path)


def main():
    """测试函数"""
    import sys
    import json
    
    if len(sys.argv) < 2:
        print("Usage: python layout_lines.py <image_path>")
        sys.exit(1)
    
    image_path = sys.argv[1]
    detector = HorizontalLineDetector()
    
    try:
        result = detector.detect_from_file(image_path)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()

