#!/usr/bin/env python3
"""
管道入口：AnswerSheetSplitter 类，协调 OCR/LLM/可视化
"""

import os
import json
from pathlib import Path
from typing import Dict, List

import cv2

from .ocr import OCRRunner
from .visualize import viz_stage0, viz_stage1, viz_stage2, viz_stage3_overview
from .utils import setup_logger, Checkpointer, extract_json_from_response, to_native
from llm.client import LLMClient
from prompts.stage1 import build_prompt as build_stage1_prompt
from prompts.stage2 import build_prompt as build_stage2_prompt


class AnswerSheetSplitter:
    """答题卡栏分割器（模块化重构版）"""

    def __init__(self, api_key: str, expected_columns: int = None, base_url: str = None, model: str = None, ocr_backend: str = "auto"):
        self.api_key = api_key
        self.expected_columns = expected_columns
        self.llm = LLMClient(api_key=api_key, base_url=base_url, model=model)
        self.ocr_backend = ocr_backend
        self.logger = None
        self._current_output_dir = None
        self._cp = lambda _m: None

    # -------- 日志与检查点 --------
    def _setup_logger(self, output_dir: Path):
        self.logger = setup_logger(output_dir)

    def _checkpoint(self, message: str):
        if not self._current_output_dir:
            return
        out_dir = Path(self._current_output_dir)
        cp = getattr(self, "_cp", None)
        if cp:
            cp(message)

    # -------- 总流程 --------
    def process(self, image_path: str, output_dir: str = "./output") -> Dict:
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        self._current_output_dir = str(output_path)
        self._setup_logger(output_path)
        self._cp = Checkpointer(output_path, logger=self.logger)
        if self.logger:
            self.logger.info(f"开始处理答题卡: {image_path}")
        self._cp("process start")

        print("=" * 60)
        print("开始处理答题卡：", image_path)
        print("=" * 60)

        # 阶段 0
        print("\n[阶段 0] 预处理 (PaddleOCR + OpenCV)...")
        if self.logger:
            self.logger.info("[阶段 0] 预处理")
        self._cp("stage0: preprocess start")
        preprocessed_data = self.stage0_preprocess(image_path)
        with open(output_path / "stage0_preprocessed.json", "w", encoding="utf-8") as f:
            json.dump(to_native(preprocessed_data), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 识别到 {len(preprocessed_data['ocr_items'])} 个文本")
        print(f"  ✓ 检测到 {len(preprocessed_data['vertical_lines'])} 条竖线")
        self._cp("stage0: preprocess done")
        try:
            viz_stage0(image_path, preprocessed_data, str(output_path))
        except Exception:
            pass

        # 阶段 1
        print("\n[阶段 1] 清洗题号 (Qwen/兼容 OpenAI)...")
        if self.logger:
            self.logger.info("[阶段 1] 清洗题号")
        self._cp("stage1: start")
        question_numbers = self.stage1_clean_questions(image_path, preprocessed_data)
        with open(output_path / "stage1_questions.json", "w", encoding="utf-8") as f:
            json.dump(to_native(question_numbers), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 保留 {len(question_numbers['question_numbers'])} 个题号")
        print(f"  ✓ 删除 {len(question_numbers.get('removed_items', []))} 个重复项")
        self._cp("stage1: done")
        try:
            viz_stage1(image_path, preprocessed_data, question_numbers, str(output_path))
        except Exception:
            pass

        # 阶段 2
        print("\n[阶段 2] 计算栏边界 (Qwen/兼容 OpenAI)...")
        if self.logger:
            self.logger.info("[阶段 2] 计算栏边界")
        self._cp("stage2: start")
        columns = self.stage2_calculate_boundaries(image_path, preprocessed_data, question_numbers)
        with open(output_path / "stage2_columns.json", "w", encoding="utf-8") as f:
            json.dump(to_native(columns), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 检测到 {len(columns['columns'])} 个栏")
        for col in columns['columns']:
            print(f"    栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")
        try:
            viz_stage2(image_path, preprocessed_data, columns, str(output_path))
        except Exception:
            pass

        # 阶段 3
        print("\n[阶段 3] 裁剪图像 (OpenCV)...")
        crop_results = self.stage3_crop_columns(image_path, columns, output_dir)
        print(f"  ✓ 已保存 {len(crop_results)} 个栏图像")
        self._cp("stage3: done")
        try:
            viz_stage3_overview(image_path, columns, str(output_path))
        except Exception:
            pass

        print("\n" + "=" * 60)
        print("处理完成！")
        print("=" * 60)

        return {
            "preprocessed": preprocessed_data,
            "question_numbers": question_numbers,
            "columns": columns,
            "cropped_files": crop_results,
        }

    # -------- 阶段 0 --------
    def stage0_preprocess(self, image_path: str) -> Dict:
        img = cv2.imread(image_path)
        if img is None:
            import numpy as np
            try:
                data = np.fromfile(image_path, dtype=np.uint8)
                img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            except Exception:
                img = None
        if img is None:
            raise FileNotFoundError(f"无法读取图片文件：{image_path}，请检查路径与权限")
        h, w = img.shape[:2]
        self._cp(f"stage0: image loaded {w}x{h}")
        orig_img = img.copy()

        target_short_side = 1500
        short_side = min(h, w)
        scale_factor = 1.0
        if target_short_side > 0 and short_side > target_short_side:
            scale_factor = target_short_side / float(short_side)
            new_w = int(round(w * scale_factor))
            new_h = int(round(h * scale_factor))
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            if self.logger:
                self.logger.debug(f"图像缩放 scale_factor={scale_factor:.4f}")
            self._cp("stage0: image resized")

        ocr = OCRRunner(backend=self.ocr_backend, logger=self.logger, checkpoint_cb=self._cp, output_dir=self._current_output_dir)
        self._cp("stage0: call OCR")
        ocr_items = ocr.run_ocr(img, scale_factor)
        self._cp(f"stage0: OCR done count={len(ocr_items)}")
        if not ocr_items and self.logger:
            self.logger.warning("OCR 没有识别到任何文本")

        self._cp("stage0: detect vertical lines")
        vertical_lines = ocr.detect_vertical_lines(orig_img)
        self._cp(f"stage0: vertical lines done count={len(vertical_lines)}")

        return {
            "image_meta": {"width": int(w), "height": int(h), "path": image_path},
            "ocr_items": ocr_items,
            "vertical_lines": vertical_lines,
        }

    # -------- 阶段 1 --------
    def stage1_clean_questions(self, image_path: str, preprocessed_data: Dict) -> Dict:
        input_data = {"image_meta": preprocessed_data["image_meta"], "ocr_items": preprocessed_data["ocr_items"]}
        if getattr(self.llm, "offline_mode", False):
            if self.logger:
                self.logger.info("[阶段 1 - 本地] 使用启发式规则清洗题号")
            return self._local_stage1_clean_questions(preprocessed_data)
        result_text = self.llm.chat(build_stage1_prompt(input_data))
        result = extract_json_from_response(result_text)
        return result

    # -------- 阶段 2 --------
    def stage2_calculate_boundaries(self, image_path: str, preprocessed_data: Dict, question_numbers: Dict) -> Dict:
        input_data = {
            "image_meta": preprocessed_data["image_meta"],
            "question_numbers": question_numbers["question_numbers"],
            "vertical_lines": preprocessed_data["vertical_lines"],
        }
        if getattr(self.llm, "offline_mode", False):
            if self.logger:
                self.logger.info("[阶段 2 - 本地] 使用竖线启发式计算栏边界")
            return self._local_stage2_calculate_boundaries(preprocessed_data, question_numbers)
        result_text = self.llm.chat(build_stage2_prompt(input_data))
        result = extract_json_from_response(result_text)
        return result

    # -------- 阶段 3 --------
    def stage3_crop_columns(self, image_path: str, columns: Dict, output_dir: str) -> List[str]:
        img = cv2.imread(image_path)
        h, w = img.shape[:2]
        cropped_files = []
        output_path = Path(output_dir)
        for col in columns['columns']:
            idx = col['index']
            x1 = max(0, int(col['x_left']))
            x2 = min(w, int(col['x_right']) + 1)
            col_img = img[:, x1:x2]
            filename = f"column_{idx}.png"
            filepath = output_path / filename
            cv2.imwrite(str(filepath), col_img)
            cropped_files.append(str(filepath))
            print(f"    保存: {filename} (宽度: {x2-x1}px)")
        return cropped_files

    # -------- 离线实现与工具 --------
    def _local_stage1_clean_questions(self, preprocessed_data: Dict) -> Dict:
        import re
        items = preprocessed_data.get("ocr_items", []) or []
        kept, removed = [], []
        patterns = [
            re.compile(r"^(\(?[（]?[ivxlcdmIVXLCDM]+[）\)]?[\.|、)]?)$"),
            re.compile(r"^\(?[（]?(\d{1,3})[）\)]?[\.|、)]?$"),
            re.compile(r"^第\s*(\d{1,3})\s*题$"),
            re.compile(r"^[ABCD]([\.|、)]?)$"),
        ]
        for it in items:
            txt = str(it.get("text", "")).strip()
            matched_num = None
            matched = False
            for p in patterns:
                m = p.match(txt)
                if m:
                    matched = True
                    if m.groups():
                        try:
                            matched_num = int(m.group(1))
                        except Exception:
                            matched_num = None
                    break
            if matched:
                kept.append({
                    "text": txt,
                    "box": it.get("box", []),
                    "cx": it.get("cx", 0.0),
                    "cy": it.get("cy", 0.0),
                    "confidence": it.get("confidence", 0.0),
                    "num": matched_num,
                    "column_hint": None,
                })
            else:
                removed.append({
                    "text": txt,
                    "cx": it.get("cx", 0.0),
                    "cy": it.get("cy", 0.0),
                    "reason": "不符合题号样式",
                })
        summary = {"final_count": len(kept), "column_count": None, "note": "本地模式：按规则匹配题号；仅供离线流程使用"}
        return {"question_numbers": kept, "removed_items": removed, "summary": summary}

    def _local_stage2_calculate_boundaries(self, preprocessed_data: Dict, question_numbers: Dict) -> Dict:
        lines = preprocessed_data.get("vertical_lines", []) or []
        width = int(preprocessed_data.get("image_meta", {}).get("width", 0) or 0)
        strong = [l for l in lines if float(l.get("length_ratio", 0.0)) >= 0.85]
        if not strong:
            strong = [l for l in lines if float(l.get("length_ratio", 0.0)) >= 0.7]
        if not strong:
            default_cols = self.expected_columns or 3
            step = width // default_cols if default_cols > 0 else width
            edges = [0] + [min(width, i * step) for i in range(1, default_cols)] + [width]
        else:
            xs = sorted(int(round(float(l.get("x", 0.0)))) for l in strong)
            merged = []
            for x in xs:
                if not merged or abs(x - merged[-1]) >= 8:
                    merged.append(x)
            edges = [0] + merged + [width]
        columns = []
        for idx in range(len(edges) - 1):
            x_left = max(0, int(edges[idx]))
            x_right = max(x_left, int(edges[idx + 1] - 1))
            columns.append({"index": idx, "x_left": x_left, "x_right": x_right})
        return {"columns": columns}