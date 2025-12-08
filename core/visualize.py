#!/usr/bin/env python3
"""
可视化模块：分阶段辅助可视化方法
"""

from pathlib import Path
from typing import Dict

import cv2
import numpy as np


def viz_stage0(image_path: str, preprocessed: Dict, output_dir: str):
    img = cv2.imread(image_path)
    if img is None:
        return
    cv2.imwrite(str(Path(output_dir) / "stage0_original.png"), img)
    vis = img.copy()
    for item in preprocessed.get("ocr_items", []):
        box = np.array(item.get("box", []), dtype=int)
        if box.shape == (4, 2):
            cv2.polylines(vis, [box], True, (255, 200, 0), 2)
        cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
        cv2.circle(vis, (cx, cy), 3, (0, 200, 255), -1)
    for line in preprocessed.get("vertical_lines", []):
        x = int(round(line.get("x", 0)))
        y1 = int(round(line.get("y1", 0)))
        y2 = int(round(line.get("y2", 0)))
        cv2.line(vis, (x, y1), (x, y2), (255, 0, 255), 2)
    cv2.imwrite(str(Path(output_dir) / "stage0_ocr_lines.png"), vis)


def viz_stage1(image_path: str, preprocessed: Dict, qn: Dict, output_dir: str):
    img = cv2.imread(image_path)
    if img is None:
        return
    vis_before = img.copy()
    for item in preprocessed.get("ocr_items", []):
        box = np.array(item.get("box", []), dtype=int)
        if box.shape == (4, 2):
            cv2.polylines(vis_before, [box], True, (180, 180, 180), 1)
        cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
        cv2.circle(vis_before, (cx, cy), 2, (180, 180, 180), -1)
    cv2.imwrite(str(Path(output_dir) / "stage1_before_all_ocr.png"), vis_before)

    vis_after = img.copy()
    for kept in qn.get("question_numbers", []):
        box = np.array(kept.get("box", []), dtype=int)
        if box.shape == (4, 2):
            cv2.polylines(vis_after, [box], True, (0, 200, 0), 2)
        cx, cy = int(kept.get("cx", 0)), int(kept.get("cy", 0))
        num = kept.get("num")
        cv2.circle(vis_after, (cx, cy), 3, (0, 200, 0), -1)
        cv2.putText(vis_after, str(num) if num is not None else "?", (cx+5, cy-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 200, 0), 1, cv2.LINE_AA)
    for removed in qn.get("removed_items", []):
        cx, cy = int(removed.get("cx", 0)), int(removed.get("cy", 0))
        cv2.line(vis_after, (cx-6, cy-6), (cx+6, cy+6), (0, 0, 255), 2)
        cv2.line(vis_after, (cx-6, cy+6), (cx+6, cy-6), (0, 0, 255), 2)
    cv2.imwrite(str(Path(output_dir) / "stage1_after_question_numbers.png"), vis_after)


def viz_stage2(image_path: str, preprocessed: Dict, columns: Dict, output_dir: str):
    img = cv2.imread(image_path)
    if img is None:
        return
    vis = img.copy()
    for line in preprocessed.get("vertical_lines", []):
        x = int(round(line.get("x", 0)))
        y1 = int(round(line.get("y1", 0)))
        y2 = int(round(line.get("y2", 0)))
        cv2.line(vis, (x, y1), (x, y2), (255, 0, 255), 1)
    h = vis.shape[0]
    for col in columns.get("columns", []):
        x_left = int(col.get("x_left", 0))
        x_right = int(col.get("x_right", 0))
        idx = col.get("index", 0)
        cv2.line(vis, (x_left, 0), (x_left, h-1), (0, 200, 0), 3)
        cv2.line(vis, (x_right, 0), (x_right, h-1), (0, 200, 0), 3)
        cv2.putText(vis, f"col {idx}", (x_left+5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0), 2, cv2.LINE_AA)
    cv2.imwrite(str(Path(output_dir) / "stage2_columns_overlay.png"), vis)


def viz_stage3_overview(image_path: str, columns: Dict, output_dir: str):
    img = cv2.imread(image_path)
    if img is None:
        return
    vis = img.copy()
    h, w = vis.shape[:2]
    for col in columns.get("columns", []):
        x1 = max(0, int(col.get("x_left", 0)))
        x2 = min(w-1, int(col.get("x_right", 0)))
        overlay = vis.copy()
        cv2.rectangle(overlay, (x1, 0), (x2, h-1), (0, 255, 0), -1)
        alpha = 0.15
        cv2.addWeighted(overlay, alpha, vis, 1 - alpha, 0, vis)
        cv2.rectangle(vis, (x1, 0), (x2, h-1), (0, 180, 0), 2)
    cv2.imwrite(str(Path(output_dir) / "stage3_overview.png"), vis)