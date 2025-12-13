#!/usr/bin/env python3
"""
OCR 与竖线检测模块
将原 answer_sheet_splitter.py 中的 OCR 相关逻辑拆分到此处。
"""

import json
import multiprocessing as mp
from pathlib import Path
from typing import List, Dict, Optional

import cv2
import numpy as np
from paddleocr import PaddleOCR


# 规避 Windows 下 oneDNN/MKL/OpenMP 冲突导致的随机崩溃
import os
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")
os.environ.setdefault("FLAGS_use_mkldnn", "0")


def detect_all_text(
    image_path: str,
    lang: str = "ch",
    target_short_side: int = 1500,
):
    """
    便捷检测方法：对单张图片进行OCR，返回所有文本块（不做过滤）。

    返回的每一项字典结构:
    {
        "text": str,            # 识别文字（原样）
        "x": float,             # 框左上角 x（映射回原始尺寸）
        "y": float,             # 框左上角 y（映射回原始尺寸）
        "score": float,         # 识别置信度
        "box": List[List[float]]# 四点框坐标（映射回原始尺寸）
    }

    与脚本 detect_and_visualize_all_text.py 的逻辑一致：
    - 大图按短边 target_short_side 进行比例缩放，减少内存占用与崩溃概率；
    - 使用 PaddleOCR.predict 统一结果结构；
    - 坐标在返回前映射回原始尺寸；
    - 仅跳过空文本，按 y、x 排序。
    """
    import cv2
    import numpy as np

    ocr = PaddleOCR(
        lang=lang,
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )

    img = cv2.imread(image_path)
    if img is None:
        # 尝试兼容中文/特殊路径读取
        try:
            import numpy as _np
            data = _np.fromfile(image_path, dtype=_np.uint8)
            img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        except Exception:
            img = None
    if img is None:
        return []

    h, w = img.shape[:2]
    short_side = min(h, w)
    scale_factor = 1.0
    if target_short_side > 0 and short_side > target_short_side:
        scale_factor = target_short_side / float(short_side)
        new_w = int(round(w * scale_factor))
        new_h = int(round(h * scale_factor))
        img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)

    results = ocr.predict(img)
    if not results:
        return []

    res_json = results[0].json
    res = res_json.get("res", res_json)
    rec_texts = res.get("rec_texts", [])
    rec_scores = res.get("rec_scores", [])
    rec_polys = res.get("rec_polys", [])
    if not rec_texts or not rec_polys:
        return []

    items = []
    for box, txt, score in zip(rec_polys, rec_texts, rec_scores):
        raw_text = str(txt).strip()
        if not raw_text:
            continue
        box_arr = np.array(box, dtype=float)
        if scale_factor != 1.0:
            box_arr = box_arr / scale_factor
        x_coords = box_arr[:, 0]
        y_coords = box_arr[:, 1]
        left = float(np.min(x_coords))
        top = float(np.min(y_coords))
        items.append({
            "text": raw_text,
            "x": left,
            "y": top,
            "score": float(score) if score is not None else 0.0,
            "box": box_arr.tolist(),
        })

    items.sort(key=lambda d: (d["y"], d["x"]))
    return items


def _safe_predict_worker(image_path: str, json_path: str):
    """子进程：调用 PaddleOCR.predict 并将结果 JSON 写入文件"""
    try:
        _ocr = PaddleOCR(
            lang='ch',
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        _img = cv2.imread(image_path)
        _results = _ocr.predict(_img)
        _res_json = _results[0].json if _results else None
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({"predict_json": _res_json}, f, ensure_ascii=False)
    except Exception as e:
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                f.write(json.dumps({"error": str(e)}))
        except Exception:
            pass


def _safe_ocr_worker(image_path: str, json_path: str):
    """子进程：调用 PaddleOCR.ocr 并将结果转为 predict 风格 JSON 写入文件"""
    try:
        _ocr = PaddleOCR(
            lang='ch',
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        _img = cv2.imread(image_path)
        _results = _ocr.ocr(_img, det=True, rec=True, cls=False)
        rec_texts, rec_scores, rec_polys = [], [], []
        lines = _results[0] if isinstance(_results, list) and len(_results) > 0 else []
        for it in lines:
            if isinstance(it, list) and len(it) >= 2:
                rec_polys.append(it[0])
                rec_texts.append(str(it[1][0]))
                sc = float(it[1][1]) if it[1][1] is not None else 0.0
                rec_scores.append(sc)
        fake = {"res": {"rec_texts": rec_texts, "rec_scores": rec_scores, "rec_polys": rec_polys}}
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump({"predict_json": fake}, f, ensure_ascii=False)
    except Exception as e:
        try:
            with open(json_path, "w", encoding="utf-8") as f:
                f.write(json.dumps({"error": str(e)}))
        except Exception:
            pass


class OCRRunner:
    """封装 OCR 运行与竖线检测逻辑"""

    def __init__(self, backend: str = "auto", logger=None, checkpoint_cb=None, output_dir: Optional[str] = None):
        self.backend = (backend or "auto").lower()
        self.logger = logger
        self.checkpoint = checkpoint_cb or (lambda m: None)
        self.output_dir = output_dir
        self.ocr = PaddleOCR(
            lang='ch',
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    # -------- OCR 主入口 --------
    def run_ocr(self, img: np.ndarray, scale_factor: float) -> List[Dict]:
        ocr_items: List[Dict] = []
        backend = self.backend
        if backend == "predict":
            try:
                results = self.ocr.predict(img)
                ocr_items = self._collect_predict_results(results, scale_factor)
            except Exception as e:
                if self.logger:
                    self.logger.error(f"predict 异常：{e}")
        elif backend == "ocr":
            try:
                results = self.ocr.ocr(img, det=True, rec=True, cls=False)
                ocr_items = self._collect_ocr_results(results, scale_factor)
            except Exception as e:
                if self.logger:
                    self.logger.error(f"ocr() 异常：{e}")
        elif backend == "safe-ocr":
            try:
                # 先尝试子进程 predict
                results = self._safe_predict(img)
                ocr_items = self._collect_predict_results(results, scale_factor)
                # 回退子进程 ocr
                if not ocr_items:
                    results2 = self._safe_ocr(img)
                    ocr_items = self._collect_predict_results(results2, scale_factor)
                # 最后本进程 predict/ocr 兜底
                if not ocr_items:
                    if self.logger:
                        self.logger.debug("safe-ocr 无结果，回退到本进程 predict/ocr")
                    try:
                        results3 = self.ocr.predict(img)
                        ocr_items = self._collect_predict_results(results3, scale_factor)
                    except Exception:
                        pass
                if not ocr_items:
                    try:
                        results4 = self.ocr.ocr(img, det=True, rec=True, cls=False)
                        ocr_items = self._collect_ocr_results(results4, scale_factor)
                    except Exception:
                        pass
            except Exception as e:
                if self.logger:
                    self.logger.error(f"safe-ocr 异常：{e}")
        else:
            # auto：优先 safe_predict，失败回退 safe_ocr
            try:
                if self.logger:
                    self.logger.debug("调用 PaddleOCR.safe_predict")
                self.checkpoint("stage0: ocr.safe_predict start")
                results = self._safe_predict(img)
                if results:
                    ocr_items = self._collect_predict_results(results, scale_factor)
                    self.checkpoint("stage0: ocr.safe_predict done")
                else:
                    raise RuntimeError("safe_predict 未返回结果")
            except Exception as e:
                if self.logger:
                    self.logger.warning(f"safe_predict 异常：{e}")
                self.checkpoint("stage0: ocr.safe_predict exception")
                try:
                    results = self._safe_ocr(img)
                    if results:
                        ocr_items = self._collect_predict_results(results, scale_factor)
                        self.checkpoint("stage0: ocr.safe_ocr done")
                except Exception as e2:
                    if self.logger:
                        self.logger.error(f"safe_ocr 异常：{e2}")

        if ocr_items:
            ocr_items.sort(key=lambda d: (d["cy"], d["cx"]))
        return ocr_items

    # -------- 结果收集与转换 --------
    def _collect_predict_results(self, results, scale_factor: float) -> List[Dict]:
        items: List[Dict] = []
        if not results:
            return items
        res_json = results[0].json
        res = res_json.get("res", res_json)
        rec_texts = res.get("rec_texts", [])
        rec_scores = res.get("rec_scores", [])
        rec_polys = res.get("rec_polys", [])
        for box, txt, score in zip(rec_polys, rec_texts, rec_scores):
            raw_text = str(txt).strip()
            if not raw_text:
                continue
            box_arr = np.array(box, dtype=float)
            if scale_factor != 1.0:
                box_arr = box_arr / scale_factor
            cx = float(np.mean(box_arr[:, 0]))
            cy = float(np.mean(box_arr[:, 1]))
            items.append({
                "text": raw_text,
                "box": box_arr.tolist(),
                "cx": float(round(cx, 2)),
                "cy": float(round(cy, 2)),
                "confidence": float(score) if score is not None else 0.0,
            })
        return items

    def _collect_ocr_results(self, results, scale_factor: float) -> List[Dict]:
        items: List[Dict] = []
        lines = results[0] if isinstance(results, list) and len(results) > 0 else []
        for item in lines:
            if isinstance(item, list) and len(item) >= 2:
                box = np.array(item[0], dtype=float)
                txt = str(item[1][0]).strip()
                score = float(item[1][1]) if item[1][1] is not None else 0.0
                if not txt:
                    continue
                if scale_factor != 1.0:
                    box = box / scale_factor
                cx = float(np.mean(box[:, 0]))
                cy = float(np.mean(box[:, 1]))
                items.append({
                    "text": txt,
                    "box": box.tolist(),
                    "cx": float(round(cx, 2)),
                    "cy": float(round(cy, 2)),
                    "confidence": score,
                })
        return items

    # -------- 子进程安全调用 --------
    def _safe_predict(self, img: np.ndarray):
        if not self.output_dir:
            return None
        out_dir = Path(self.output_dir)
        tmp_img = out_dir / "_tmp_stage0_predict.png"
        tmp_json = out_dir / "_tmp_stage0_predict.json"
        try:
            cv2.imwrite(str(tmp_img), img)
        except Exception:
            return None
        self.checkpoint("stage0: safe_predict spawn")

        ctx = mp.get_context("spawn")
        p = ctx.Process(target=_safe_predict_worker, args=(str(tmp_img), str(tmp_json)))
        p.start()
        self.checkpoint("stage0: safe_predict started")
        p.join(120)

        if p.is_alive():
            try:
                p.terminate()
            except Exception:
                pass
            self.checkpoint("stage0: safe_predict timeout -> terminated")
            return None
        if p.exitcode is None or p.exitcode != 0:
            self.checkpoint(f"stage0: safe_predict exitcode={p.exitcode}")
            return None

        try:
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            predict_json = data.get("predict_json")
            if predict_json:
                class DummyRes:
                    def __init__(self, js):
                        self.json = js
                return [DummyRes(predict_json)]
            else:
                self.checkpoint("stage0: safe_predict returned empty json")
        except Exception:
            self.checkpoint("stage0: safe_predict read/parse error")
            return None
        finally:
            try:
                tmp_img.unlink(missing_ok=True)
            except Exception:
                pass
        return None

    def _safe_ocr(self, img: np.ndarray):
        if not self.output_dir:
            return None
        out_dir = Path(self.output_dir)
        tmp_img = out_dir / "_tmp_stage0_ocr.png"
        tmp_json = out_dir / "_tmp_stage0_ocr.json"
        try:
            cv2.imwrite(str(tmp_img), img)
        except Exception:
            return None
        self.checkpoint("stage0: safe_ocr spawn")

        ctx = mp.get_context("spawn")
        p = ctx.Process(target=_safe_ocr_worker, args=(str(tmp_img), str(tmp_json)))
        p.start()
        self.checkpoint("stage0: safe_ocr started")
        p.join(120)
        if p.is_alive():
            try:
                p.terminate()
            except Exception:
                pass
            self.checkpoint("stage0: safe_ocr timeout -> terminated")
            return None
        if p.exitcode is None or p.exitcode != 0:
            self.checkpoint(f"stage0: safe_ocr exitcode={p.exitcode}")
            return None
        try:
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            predict_json = data.get("predict_json")
            if predict_json:
                class DummyRes:
                    def __init__(self, js):
                        self.json = js
                return [DummyRes(predict_json)]
            else:
                self.checkpoint("stage0: safe_ocr returned empty json")
        except Exception:
            self.checkpoint("stage0: safe_ocr read/parse error")
            return None
        finally:
            try:
                tmp_img.unlink(missing_ok=True)
            except Exception:
                pass
        return None

    # -------- 竖线检测 --------
    def detect_vertical_lines(self, img: np.ndarray) -> List[Dict]:
        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 30))
        vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_v)
        lines = cv2.HoughLinesP(
            vertical,
            rho=1,
            theta=np.pi/180,
            threshold=100,
            minLineLength=h * 0.3,
            maxLineGap=20
        )

        vertical_lines = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = [int(v) for v in line[0]]
                if abs(x2 - x1) < 10:
                    x_avg = float((x1 + x2) / 2.0)
                    y_start = float(min(y1, y2))
                    y_end = float(max(y1, y2))
                    length = float(y_end - y_start)
                    vertical_lines.append({
                        "x": float(round(x_avg, 2)),
                        "y1": float(round(y_start, 2)),
                        "y2": float(round(y_end, 2)),
                        "length": float(round(length, 2)),
                        "length_ratio": float(round(length / float(h), 3))
                    })

        vertical_lines.sort(key=lambda l: l["x"])

        merged_lines = []
        i = 0
        while i < len(vertical_lines):
            current = vertical_lines[i]
            cluster = [current]
            j = i + 1
            while j < len(vertical_lines) and vertical_lines[j]["x"] - current["x"] < 10:
                cluster.append(vertical_lines[j])
                j += 1
            merged_lines.append({
                "x": round(sum(l["x"] for l in cluster) / len(cluster), 2),
                "y1": round(min(l["y1"] for l in cluster), 2),
                "y2": round(max(l["y2"] for l in cluster), 2),
                "length": round(max(l["length"] for l in cluster), 2),
                "length_ratio": round(max(l["length_ratio"] for l in cluster), 3)
            })
            i = j

        return merged_lines


class PaddleOCREngine:
    def __init__(self, lang: str = 'ch'):
        self._ocr = PaddleOCR(
            lang=lang,
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )

    def ocr(self, img):
        results = self._ocr.predict(img)
        if not results:
            return []
        res_json = results[0].json
        res = res_json.get("res", res_json)
        rec_texts = res.get("rec_texts", [])
        rec_scores = res.get("rec_scores", [])
        rec_polys = res.get("rec_polys", [])
        lines = []
        for box, txt, score in zip(rec_polys, rec_texts, rec_scores):
            lines.append([box, (str(txt), float(score) if score is not None else 0.0)])
        return [lines]
