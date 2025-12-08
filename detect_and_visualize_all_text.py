#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
使用 PaddleOCR 从图像中识别所有文字并可视化画框的 DEMO。

用法：
    python detect_and_visualize_all_text.py input.jpg [output.jpg]

示例：
    python detect_and_visualize_all_text.py exam.jpg exam_all_text.jpg

如果不提供 output.jpg，默认输出到 input 同目录下的 *_all_text.jpg
"""

import sys
import json
from typing import List, Dict, Any
import os
import cv2
import numpy as np
try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = None
    ImageDraw = None
    ImageFont = None

# 规避 Windows 下 oneDNN/MKL/OpenMP 冲突导致的随机崩溃
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")

from paddleocr import PaddleOCR


# =========================
# 1. 核心处理函数：识别所有文字
# =========================
def detect_all_text(
    image_path: str,
    lang: str = "ch",
    target_short_side: int = 1500,
) -> List[Dict[str, Any]]:
    """
    对单张图像进行 OCR，并返回所有识别到的文字的坐标及框信息。
    
    返回的每一项字典结构：
    {
        "text": "识别到的文字",
        "x": 150.0,
        "y": 200.0,
        "score": 0.992,
        "box": [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
    }
    """
    # 1. 初始化 OCR
    ocr = PaddleOCR(
        lang=lang,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )

    # 2. 读图
    img = cv2.imread(image_path)
    if img is None:
        print(f"❌ 无法读取图像: {image_path}")
        return []

    # 根据需求：当图像像素过大时，缩放到短边不超过 target_short_side（保持比例）
    h, w = img.shape[:2]
    short_side = min(h, w)
    scale_factor = 1.0
    if target_short_side > 0 and short_side > target_short_side:
        scale_factor = target_short_side / float(short_side)
        new_w = int(round(w * scale_factor))
        new_h = int(round(h * scale_factor))
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
        print(f"🔧 已缩放图像: ({w}x{h}) -> ({new_w}x{new_h})，短边≤{target_short_side}")

    print("📝 正在进行 OCR 识别...")

    # 使用 predict 接口
    results = ocr.predict(img)
    if not results:
        print("⚠ 没有识别到任何文本。")
        return []

    # 3. 取第 1 页结果并转成 dict
    res_json = results[0].json
    
    # 有些版本外面会包一层 {"res": {...}}
    if "res" in res_json:
        res = res_json["res"]
    else:
        res = res_json

    rec_texts = res.get("rec_texts", [])
    rec_scores = res.get("rec_scores", [])
    rec_polys = res.get("rec_polys", [])

    if not rec_texts or not rec_polys:
        print("⚠ OCR 没有返回 rec_texts/rec_polys。")
        return []

    all_text_items: List[Dict[str, Any]] = []

    # 4. 遍历所有 OCR 结果，不进行任何过滤
    for box, txt, score in zip(rec_polys, rec_texts, rec_scores):
        raw_text = str(txt).strip()
        
        # 只跳过完全空的文本
        if not raw_text:
            continue

        box_arr = np.array(box, dtype=float)
        # 如果做过缩放，则把坐标映射回原始尺寸
        if scale_factor != 1.0:
            box_arr = box_arr / scale_factor
        x_coords = box_arr[:, 0]
        y_coords = box_arr[:, 1]
        left = float(np.min(x_coords))
        top = float(np.min(y_coords))

        all_text_items.append(
            {
                "text": raw_text,  # 保留原始识别文字
                "x": left,
                "y": top,
                "score": float(score),
                "box": box_arr.tolist(),
            }
        )

    # 5. 按 y 再按 x 排序（从上到下，从左到右）
    all_text_items.sort(key=lambda d: (d["y"], d["x"]))

    return all_text_items


# =========================
# 2. 可视化：在图片上画框并写上识别到的文字
# =========================
def visualize_all_text(
    image_path: str,
    text_items: List[Dict[str, Any]],
    output_path: str,
) -> None:
    """
    在原图上画出所有文字的框和内容，并保存到 output_path。
    """
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"无法读取图像: {image_path}")

    # 先画框（OpenCV）
    for item in text_items:
        box = item["box"]
        pts = np.array(box, dtype=np.int32)
        cv2.polylines(img, [pts], isClosed=True, color=(0, 255, 0), thickness=2)

    # 使用 PIL 写中文文字，避免 OpenCV 字体不支持中文导致问号
    if Image is not None and ImageDraw is not None and ImageFont is not None:
        img_pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)

        def load_cn_font(size: int):
            candidates = [
                r"C:\\Windows\\Fonts\\msyh.ttc",    # 微软雅黑
                r"C:\\Windows\\Fonts\\msyh.ttf",
                r"C:\\Windows\\Fonts\\simhei.ttf",  # 黑体
                r"C:\\Windows\\Fonts\\simsun.ttc",  # 宋体(ttc)
                r"C:\\Windows\\Fonts\\SimSun.ttf",
            ]
            for path in candidates:
                if os.path.exists(path):
                    try:
                        return ImageFont.truetype(path, size=size)
                    except Exception:
                        continue
            return ImageFont.load_default()

        font = load_cn_font(size=16)

        for item in text_items:
            text = item["text"]
            x = int(item["x"])
            y = int(item["y"]) - 5

            try:
                # 背景矩形
                if hasattr(draw, "textbbox"):
                    bbox = draw.textbbox((x, y), text, font=font)
                    bx0, by0, bx1, by1 = bbox
                else:
                    w, h = draw.textsize(text, font=font)
                    bx0, by0, bx1, by1 = x, y - h, x + w, y
                draw.rectangle((bx0 - 2, by0 - 2, bx1 + 2, by1 + 2), fill=(255, 255, 255))
                # 写文字
                draw.text((x, max(15, y)), text, font=font, fill=(0, 0, 255))
            except Exception:
                # 回退到 OpenCV（可能仍显示问号）
                cv2.putText(
                    img,
                    text,
                    (x, max(15, y)),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 0, 0),
                    1,
                    cv2.LINE_AA,
                )

        img = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)
    else:
        # 无 PIL 时保持原行为（可能会出现问号）
        for item in text_items:
            text = item["text"]
            x = int(item["x"])
            y = int(item["y"]) - 5
            text_size = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)[0]
            cv2.rectangle(
                img,
                (x, y - text_size[1] - 5),
                (x + text_size[0] + 5, y + 5),
                (255, 255, 255),
                -1,
            )
            cv2.putText(
                img,
                text,
                (x, max(15, y)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (255, 0, 0),
                1,
                cv2.LINE_AA,
            )

    cv2.imwrite(output_path, img)
    print(f"✅ 已保存可视化图片到: {output_path}")


# =========================
# 3. 命令行入口
# =========================
def main():
    if len(sys.argv) < 2:
        print("用法: python detect_and_visualize_all_text.py input.jpg [output.jpg]")
        sys.exit(1)

    image_path = sys.argv[1]
    if len(sys.argv) >= 3:
        output_path = sys.argv[2]
    else:
        # 默认输出名：在文件名后加 _all_text
        root, ext = os.path.splitext(image_path)
        output_path = root + "_all_text" + (ext or ".jpg")

    print(f"▶ 正在处理图像: {image_path}")

    # 1. 识别所有文字
    text_items = detect_all_text(image_path, lang="ch")

    if not text_items:
        print("❌ 没有识别到任何文字。")
        return

    print(f"\n=== 共识别到 {len(text_items)} 个文本块（按从上到下排序） ===")
    for idx, item in enumerate(text_items, start=1):
        print(
            f"{idx}. 「{item['text']}」 at (x={item['x']:.1f}, y={item['y']:.1f}), "
            f"score={item['score']:.3f}"
        )

    print("\n=== JSON 结果（可直接用在代码里） ===")
    print(json.dumps(text_items, ensure_ascii=False, indent=2))

    # 2. 可视化画框
    visualize_all_text(image_path, text_items, output_path)


if __name__ == "__main__":
    main()

