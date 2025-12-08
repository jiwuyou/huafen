#!/usr/bin/env python3
"""
答题卡栏分割系统 - 入口文件（重构后）
将核心逻辑拆分到 core/ 与 llm/、prompts/ 模块，保持对外 API 兼容。
"""

import os
from pathlib import Path

from core.pipeline import AnswerSheetSplitter

    def _setup_logger(self, output_dir: Path):
        """为当前输出目录配置日志到文件与控制台"""
        # 为不同输出目录创建独立 logger，避免重复 handler
        logger_name = f"AnswerSheetSplitter[{str(output_dir)}]"
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.DEBUG)

        # 清理旧 handler
        for h in list(logger.handlers):
            logger.removeHandler(h)

        fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        # 控制台
        ch = logging.StreamHandler(sys.stdout)
        ch.setLevel(logging.INFO)
        ch.setFormatter(fmt)
        logger.addHandler(ch)
        # 文件
        fh = logging.FileHandler(str(output_dir / "pipeline.log"), encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

        self.logger = logger

    def _checkpoint(self, message: str):
        """写入轻量级检查点到输出目录，帮助定位崩溃前一步"""
        out_dir = self._current_output_dir
        ts = datetime.now().isoformat(timespec="seconds")
        if not out_dir:
            return
        try:
            # 追加到 text 文件（便于快速查看）
            with open(Path(out_dir) / "last_checkpoint.txt", "a", encoding="utf-8") as f:
                f.write(f"{ts} {message}\n")
        except Exception:
            pass
        try:
            # 覆盖写入 JSON（便于程序化读取）
            with open(Path(out_dir) / "progress.json", "w", encoding="utf-8") as f:
                json.dump({"timestamp": ts, "message": message}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        if self.logger:
            self.logger.debug(f"[checkpoint] {message}")
        
    def process(self, image_path: str, output_dir: str = "./output") -> Dict:
        """
        完整处理流程
        
        Args:
            image_path: 输入图片路径
            output_dir: 输出目录
            
        Returns:
            处理结果字典
        """
        # 创建输出目录
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)
        # 配置日志并记录检查点
        self._current_output_dir = str(output_path)
        self._setup_logger(output_path)
        if self.logger:
            self.logger.info(f"开始处理答题卡: {image_path}")
        self._checkpoint(f"process start: {image_path}")
        
        print("=" * 60)
        print("开始处理答题卡：", image_path)
        print("=" * 60)
        
        # 阶段 0: 预处理
        print("\n[阶段 0] 预处理 (PaddleOCR + OpenCV)...")
        if self.logger:
            self.logger.info("[阶段 0] 预处理")
        self._checkpoint("stage0: preprocess start")
        preprocessed_data = self.stage0_preprocess(image_path)
        
        # 保存预处理结果（确保纯 Python 原生类型）
        with open(output_path / "stage0_preprocessed.json", "w", encoding="utf-8") as f:
            json.dump(self._to_native(preprocessed_data), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 识别到 {len(preprocessed_data['ocr_items'])} 个文本")
        print(f"  ✓ 检测到 {len(preprocessed_data['vertical_lines'])} 条竖线")
        if self.logger:
            self.logger.info(f"阶段 0 完成：ocr_items={len(preprocessed_data['ocr_items'])}, vertical_lines={len(preprocessed_data['vertical_lines'])}")
        self._checkpoint("stage0: preprocess done")
        # 阶段 0 可视化（前后：原图/叠加 OCR 与竖线）
        try:
            self._viz_stage0(image_path, preprocessed_data, str(output_path))
        except Exception as _:
            pass
        
        # 阶段 1: 清洗题号
        print("\n[阶段 1] 清洗题号 (Qwen/兼容 OpenAI)...")
        if self.logger:
            self.logger.info("[阶段 1] 清洗题号")
        self._checkpoint("stage1: start")
        question_numbers = self.stage1_clean_questions(image_path, preprocessed_data)
        
        # 保存题号清洗结果
        with open(output_path / "stage1_questions.json", "w", encoding="utf-8") as f:
            json.dump(self._to_native(question_numbers), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 保留 {len(question_numbers['question_numbers'])} 个题号")
        print(f"  ✓ 删除 {len(question_numbers.get('removed_items', []))} 个重复项")
        if self.logger:
            self.logger.info(f"阶段 1 完成：kept={len(question_numbers['question_numbers'])}, removed={len(question_numbers.get('removed_items', []))}")
        self._checkpoint("stage1: done")
        # 阶段 1 可视化（前后：全部 OCR/清洗后的题号与移除项）
        try:
            self._viz_stage1(image_path, preprocessed_data, question_numbers, str(output_path))
        except Exception as _:
            pass
        
        # 阶段 2: 计算栏边界
        print("\n[阶段 2] 计算栏边界 (Qwen/兼容 OpenAI)...")
        if self.logger:
            self.logger.info("[阶段 2] 计算栏边界")
        self._checkpoint("stage2: start")
        columns = self.stage2_calculate_boundaries(
            image_path, 
            preprocessed_data,
            question_numbers
        )
        
        # 保存栏边界结果
        with open(output_path / "stage2_columns.json", "w", encoding="utf-8") as f:
            json.dump(self._to_native(columns), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 检测到 {len(columns['columns'])} 个栏")
        for col in columns['columns']:
            print(f"    栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")
        # 阶段 2 可视化（前后：竖线参考/最终栏边界叠加）
        try:
            self._viz_stage2(image_path, preprocessed_data, columns, str(output_path))
        except Exception as _:
            pass
        
        # 阶段 3: 裁剪图像
        print("\n[阶段 3] 裁剪图像 (OpenCV)...")
        crop_results = self.stage3_crop_columns(image_path, columns, output_dir)
        print(f"  ✓ 已保存 {len(crop_results)} 个栏图像")
        if self.logger:
            self.logger.info(f"阶段 3 完成：裁剪 {len(crop_results)} 个栏")
        self._checkpoint("stage3: done")
        # 阶段 3 可视化（后：裁剪结果已单独保存；附加总览图）
        try:
            self._viz_stage3_overview(image_path, columns, str(output_path))
        except Exception as _:
            pass
        
        print("\n" + "=" * 60)
        print("处理完成！")
        print("=" * 60)
        
        return {
            "preprocessed": preprocessed_data,
            "question_numbers": question_numbers,
            "columns": columns,
            "cropped_files": crop_results
        }
    
    # ==================== 阶段 0: 预处理 ====================
    
    def stage0_preprocess(self, image_path: str) -> Dict:
        """
        阶段 0: 使用 PaddleOCR + OpenCV 预处理
        
        Returns:
            {
                "image_meta": {"width": W, "height": H},
                "ocr_items": [...],
                "vertical_lines": [...]
            }
        """
        # 读取图像
        # 更稳健的读图（兼容 Windows 路径/编码问题）
        img = cv2.imread(image_path)
        if img is None:
            try:
                data = np.fromfile(image_path, dtype=np.uint8)
                img = cv2.imdecode(data, cv2.IMREAD_COLOR)
            except Exception:
                img = None
        if img is None:
            raise FileNotFoundError(f"无法读取图片文件：{image_path}，请检查路径与权限")
        h, w = img.shape[:2]
        # 检查点：图像加载成功
        self._checkpoint(f"stage0: image loaded {w}x{h}")
        # 保留原始尺寸图像用于竖线检测，保证坐标与 OCR 映射后的坐标一致
        orig_img = img.copy()
        
        # 1. 根据 demo，短边缩放到不超过 1500 像素
        target_short_side = 1500
        short_side = min(h, w)
        scale_factor = 1.0
        if target_short_side > 0 and short_side > target_short_side:
            scale_factor = target_short_side / float(short_side)
            new_w = int(round(w * scale_factor))
            new_h = int(round(h * scale_factor))
            img = cv2.resize(img, (new_w, new_h), interpolation=cv2.INTER_AREA)
            print(f"  🔧 已缩放图像: ({w}x{h}) -> ({new_w}x{new_h})，短边≤{target_short_side}")
            if self.logger:
                self.logger.debug(f"图像缩放 scale_factor={scale_factor:.4f}")
            self._checkpoint("stage0: image resized")

        # 2. OCR 识别（严格参考 detect_and_visualize_all_text.py 的实现）
        self._checkpoint("stage0: call OCR")
        ocr_items: List[Dict] = self._run_ocr(img, scale_factor)
        self._checkpoint(f"stage0: OCR done count={len(ocr_items)}")
        if not ocr_items:
            print("  ⚠️ OCR 没有识别到任何文本。")
        
        # 3. 检测竖线（在原始尺寸图像上进行，坐标一致）
        self._checkpoint("stage0: detect vertical lines")
        vertical_lines = self._detect_vertical_lines(orig_img)
        self._checkpoint(f"stage0: vertical lines done count={len(vertical_lines)}")
        
        return {
            "image_meta": {
                "width": int(w),
                "height": int(h),
                "path": image_path
            },
            "ocr_items": ocr_items,
            "vertical_lines": vertical_lines
        }
    
    def _detect_vertical_lines(self, img: np.ndarray) -> List[Dict]:
        """
        检测图像中的长竖线
        
        Args:
            img: 输入图像
            
        Returns:
            竖线列表，每条线包含 x, y1, y2, length
        """
        h, w = img.shape[:2]
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        # 二值化
        _, binary = cv2.threshold(gray, 127, 255, cv2.THRESH_BINARY_INV)
        
        # 形态学操作：提取竖线
        kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 30))
        vertical = cv2.morphologyEx(binary, cv2.MORPH_OPEN, kernel_v)
        
        # 霍夫变换检测直线
        lines = cv2.HoughLinesP(
            vertical,
            rho=1,
            theta=np.pi/180,
            threshold=100,
            minLineLength=h * 0.3,  # 至少占图像高度的 30%
            maxLineGap=20
        )
        
        vertical_lines = []
        if lines is not None:
            for line in lines:
                x1, y1, x2, y2 = [int(v) for v in line[0]]
                
                # 只保留接近垂直的线（角度容差 ±5 度）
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
        
        # 按 x 坐标排序
        vertical_lines.sort(key=lambda l: l["x"])
        
        # 合并相近的竖线（x 坐标差 < 10px）
        merged_lines = []
        i = 0
        while i < len(vertical_lines):
            current = vertical_lines[i]
            # 查找相近的线
            cluster = [current]
            j = i + 1
            while j < len(vertical_lines) and vertical_lines[j]["x"] - current["x"] < 10:
                cluster.append(vertical_lines[j])
                j += 1
            
            # 取平均值
            merged_lines.append({
                "x": round(sum(l["x"] for l in cluster) / len(cluster), 2),
                "y1": round(min(l["y1"] for l in cluster), 2),
                "y2": round(max(l["y2"] for l in cluster), 2),
                "length": round(max(l["length"] for l in cluster), 2),
                "length_ratio": round(max(l["length_ratio"] for l in cluster), 3)
            })
            i = j
        
        return merged_lines

    def _run_ocr(self, img: np.ndarray, scale_factor: float) -> List[Dict]:
        """运行 OCR，根据后端选择执行，统一输出格式。

        后端说明：
        - auto：优先 safe_predict，失败回退 safe_ocr
        - predict：仅使用主进程 predict（不推荐）
        - ocr：仅使用主进程 ocr()
        - safe-ocr：仅使用子进程 ocr()
        """
        ocr_items: List[Dict] = []
        backend = (self.ocr_backend or "auto").lower()
        # 分支选择
        if backend == "predict":
            # 仅主进程 predict（高风险）
            try:
                results = self.ocr.predict(img)
                ocr_items = self._collect_predict_results(results, scale_factor)
            except Exception as e:
                print(f"  ❌ predict 接口异常：{e}")
                if self.logger:
                    self.logger.error(f"predict 异常：{e}")
        elif backend == "ocr":
            try:
                results = self.ocr.ocr(img, det=True, rec=True, cls=False)
                ocr_items = self._collect_ocr_results(results, scale_factor)
            except Exception as e:
                print(f"  ❌ ocr() 接口异常：{e}")
                if self.logger:
                    self.logger.error(f"ocr() 异常：{e}")
        elif backend == "safe-ocr":
            # 仅使用子进程 ocr()
            try:
                results = self._safe_ocr(img)
                ocr_items = self._collect_predict_results(results, scale_factor)
            except Exception as e:
                print(f"  ❌ safe-ocr 异常：{e}")
                if self.logger:
                    self.logger.error(f"safe-ocr 异常：{e}")
        else:
            # auto：优先 safe_predict，失败回退 safe_ocr
            try:
                if self.logger:
                    self.logger.debug("调用 PaddleOCR.safe_predict")
                self._checkpoint("stage0: ocr.safe_predict start")
                results = self._safe_predict(img)
                if results:
                    ocr_items = self._collect_predict_results(results, scale_factor)
                    self._checkpoint("stage0: ocr.safe_predict done")
                else:
                    raise RuntimeError("safe_predict 未返回结果")
            except Exception as e:
                print(f"  ⚠️ safe_predict 异常，回退 safe_ocr：{e}")
                if self.logger:
                    self.logger.warning(f"safe_predict 异常：{e}")
                self._checkpoint("stage0: ocr.safe_predict exception")
                # 回退 safe_ocr
                try:
                    results = self._safe_ocr(img)
                    if results:
                        ocr_items = self._collect_predict_results(results, scale_factor)
                        self._checkpoint("stage0: ocr.safe_ocr done")
                except Exception as e2:
                    print(f"  ❌ safe_ocr 也失败：{e2}")
                    if self.logger:
                        self.logger.error(f"safe_ocr 异常：{e2}")

        # 2) 若 predict 无结果，回退到 PaddleOCR.ocr（旧接口）
        # 若仍无结果，记录并返回空

        # 排序：先按 y 再按 x
        if ocr_items:
            ocr_items.sort(key=lambda d: (d["cy"], d["cx"]))
        return ocr_items

    def _collect_predict_results(self, results, scale_factor: float) -> List[Dict]:
        """从 predict 风格结果提取统一 ocr_items"""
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
        """从 ocr() 风格结果提取统一 ocr_items"""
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

    def _safe_predict(self, img: np.ndarray):
        """在子进程中运行 PaddleOCR.predict，避免崩溃影响主进程。

        返回与 self.ocr.predict(img) 等价的结果结构；失败或超时返回 None。
        """
        if self._current_output_dir is None:
            return None
        out_dir = Path(self._current_output_dir)
        tmp_img = out_dir / "_tmp_stage0_predict.png"
        tmp_json = out_dir / "_tmp_stage0_predict.json"
        try:
            cv2.imwrite(str(tmp_img), img)
        except Exception:
            return None
        self._checkpoint("stage0: safe_predict spawn")

        def worker(image_path: str, json_path: str):
            try:
                from paddleocr import PaddleOCR
                import json as _json
                import cv2 as _cv2
                # 与主进程保持相同初始化参数
                _ocr = PaddleOCR(
                    lang='ch',
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                )
                _img = _cv2.imread(image_path)
                _results = _ocr.predict(_img)
                # 为简化父进程解析，直接将结果 json 写入文件
                _res_json = _results[0].json if _results else None
                with open(json_path, "w", encoding="utf-8") as f:
                    _json.dump({"predict_json": _res_json}, f, ensure_ascii=False)
            except Exception as e:
                with open(json_path, "w", encoding="utf-8") as f:
                    f.write(_json.dumps({"error": str(e)}))

        ctx = mp.get_context("spawn")
        p = ctx.Process(target=_safe_predict_worker, args=(str(tmp_img), str(tmp_json)))
        p.start()
        self._checkpoint("stage0: safe_predict started")
        p.join(120)  # 最长等待 120 秒

        # 若超时或异常，终止子进程
        if p.is_alive():
            try:
                p.terminate()
            except Exception:
                pass
            self._checkpoint("stage0: safe_predict timeout -> terminated")
            return None
        if p.exitcode is None or p.exitcode != 0:
            self._checkpoint(f"stage0: safe_predict exitcode={p.exitcode}")
            return None

        # 读取结果文件
        try:
            data = json.loads(tmp_json.read_text(encoding="utf-8"))
            predict_json = data.get("predict_json")
            if predict_json:
                class DummyRes:
                    def __init__(self, js):
                        self.json = js
                return [DummyRes(predict_json)]
            else:
                self._checkpoint("stage0: safe_predict returned empty json")
        except Exception:
            self._checkpoint("stage0: safe_predict read/parse error")
            return None
        finally:
            # 清理临时图片（日志保留 json 便于定位）
            try:
                tmp_img.unlink(missing_ok=True)
            except Exception:
                pass
        return None

    def _safe_ocr(self, img: np.ndarray):
        """在子进程中运行 PaddleOCR.ocr，避免崩溃影响主进程。返回与 predict 统一的包装结果。"""
        if self._current_output_dir is None:
            return None
        out_dir = Path(self._current_output_dir)
        tmp_img = out_dir / "_tmp_stage0_ocr.png"
        tmp_json = out_dir / "_tmp_stage0_ocr.json"
        try:
            cv2.imwrite(str(tmp_img), img)
        except Exception:
            return None
        self._checkpoint("stage0: safe_ocr spawn")

        def worker(image_path: str, json_path: str):
            try:
                from paddleocr import PaddleOCR
                import json as _json
                import cv2 as _cv2
                _ocr = PaddleOCR(
                    lang='ch',
                    use_doc_orientation_classify=False,
                    use_doc_unwarping=False,
                    use_textline_orientation=False,
                )
                _img = _cv2.imread(image_path)
                _results = _ocr.ocr(_img, det=True, rec=True, cls=False)
                # 将 ocr() 结果转为 predict 风格 JSON，减少父进程适配复杂度
                rec_texts = []
                rec_scores = []
                rec_polys = []
                lines = _results[0] if isinstance(_results, list) and len(_results) > 0 else []
                for it in lines:
                    if isinstance(it, list) and len(it) >= 2:
                        rec_polys.append(it[0])
                        rec_texts.append(str(it[1][0]))
                        sc = float(it[1][1]) if it[1][1] is not None else 0.0
                        rec_scores.append(sc)
                fake = {"res": {"rec_texts": rec_texts, "rec_scores": rec_scores, "rec_polys": rec_polys}}
                with open(json_path, "w", encoding="utf-8") as f:
                    _json.dump({"predict_json": fake}, f, ensure_ascii=False)
            except Exception as e:
                with open(json_path, "w", encoding="utf-8") as f:
                    f.write(_json.dumps({"error": str(e)}))

        ctx = mp.get_context("spawn")
        p = ctx.Process(target=_safe_ocr_worker, args=(str(tmp_img), str(tmp_json)))
        p.start()
        self._checkpoint("stage0: safe_ocr started")
        p.join(120)
        if p.is_alive():
            try:
                p.terminate()
            except Exception:
                pass
            self._checkpoint("stage0: safe_ocr timeout -> terminated")
            return None
        if p.exitcode is None or p.exitcode != 0:
            self._checkpoint(f"stage0: safe_ocr exitcode={p.exitcode}")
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
                self._checkpoint("stage0: safe_ocr returned empty json")
        except Exception:
            self._checkpoint("stage0: safe_ocr read/parse error")
            return None
        finally:
            try:
                tmp_img.unlink(missing_ok=True)
            except Exception:
                pass
        return None

    # ==================== 可视化辅助 ====================

    def _viz_stage0(self, image_path: str, preprocessed: Dict, output_dir: str):
        """阶段 0 可视化：保存原图与叠加 OCR/竖线图"""
        img = cv2.imread(image_path)
        if img is None:
            return
        # 保存原图
        cv2.imwrite(str(Path(output_dir) / "stage0_original.png"), img)

        vis = img.copy()
        # 叠加 OCR 框与中心点
        for item in preprocessed.get("ocr_items", []):
            box = np.array(item.get("box", []), dtype=int)
            if box.shape == (4, 2):
                cv2.polylines(vis, [box], True, (255, 200, 0), 2)
            cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
            cv2.circle(vis, (cx, cy), 3, (0, 200, 255), -1)
        # 叠加竖线
        for line in preprocessed.get("vertical_lines", []):
            x = int(round(line.get("x", 0)))
            y1 = int(round(line.get("y1", 0)))
            y2 = int(round(line.get("y2", 0)))
            cv2.line(vis, (x, y1), (x, y2), (255, 0, 255), 2)
        cv2.imwrite(str(Path(output_dir) / "stage0_ocr_lines.png"), vis)

    def _viz_stage1(self, image_path: str, preprocessed: Dict, qn: Dict, output_dir: str):
        """阶段 1 可视化：全部 OCR 与清洗后的题号对比"""
        img = cv2.imread(image_path)
        if img is None:
            return
        # 前：全部 OCR（淡色）
        vis_before = img.copy()
        for item in preprocessed.get("ocr_items", []):
            box = np.array(item.get("box", []), dtype=int)
            if box.shape == (4, 2):
                cv2.polylines(vis_before, [box], True, (180, 180, 180), 1)
            cx, cy = int(item.get("cx", 0)), int(item.get("cy", 0))
            cv2.circle(vis_before, (cx, cy), 2, (180, 180, 180), -1)
        cv2.imwrite(str(Path(output_dir) / "stage1_before_all_ocr.png"), vis_before)

        # 后：保留题号（绿色）与移除项（红色）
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
            # 画十字标记表示删除
            cv2.line(vis_after, (cx-6, cy-6), (cx+6, cy+6), (0, 0, 255), 2)
            cv2.line(vis_after, (cx-6, cy+6), (cx+6, cy-6), (0, 0, 255), 2)
        cv2.imwrite(str(Path(output_dir) / "stage1_after_question_numbers.png"), vis_after)

    def _viz_stage2(self, image_path: str, preprocessed: Dict, columns: Dict, output_dir: str):
        """阶段 2 可视化：叠加竖线与最终栏边界"""
        img = cv2.imread(image_path)
        if img is None:
            return
        vis = img.copy()
        # 参考竖线（紫色）
        for line in preprocessed.get("vertical_lines", []):
            x = int(round(line.get("x", 0)))
            y1 = int(round(line.get("y1", 0)))
            y2 = int(round(line.get("y2", 0)))
            cv2.line(vis, (x, y1), (x, y2), (255, 0, 255), 1)
        # 栏边界（绿色粗线）
        h = vis.shape[0]
        for col in columns.get("columns", []):
            x_left = int(col.get("x_left", 0))
            x_right = int(col.get("x_right", 0))
            idx = col.get("index", 0)
            cv2.line(vis, (x_left, 0), (x_left, h-1), (0, 200, 0), 3)
            cv2.line(vis, (x_right, 0), (x_right, h-1), (0, 200, 0), 3)
            cv2.putText(vis, f"col {idx}", (x_left+5, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 0), 2, cv2.LINE_AA)
        cv2.imwrite(str(Path(output_dir) / "stage2_columns_overlay.png"), vis)

    def _viz_stage3_overview(self, image_path: str, columns: Dict, output_dir: str):
        """阶段 3 可视化：总览图（叠加裁剪区域轮廓）"""
        img = cv2.imread(image_path)
        if img is None:
            return
        vis = img.copy()
        h, w = vis.shape[:2]
        for col in columns.get("columns", []):
            x1 = max(0, int(col.get("x_left", 0)))
            x2 = min(w-1, int(col.get("x_right", 0)))
            # 用半透明覆盖表示区域
            overlay = vis.copy()
            cv2.rectangle(overlay, (x1, 0), (x2, h-1), (0, 255, 0), -1)
            alpha = 0.15
            cv2.addWeighted(overlay, alpha, vis, 1 - alpha, 0, vis)
            cv2.rectangle(vis, (x1, 0), (x2, h-1), (0, 180, 0), 2)
        cv2.imwrite(str(Path(output_dir) / "stage3_overview.png"), vis)
    
    # ==================== 阶段 1: 清洗题号 ====================
    
    def stage1_clean_questions(self, image_path: str, preprocessed_data: Dict) -> Dict:
        """
        阶段 1: 使用 Qwen（OpenAI 兼容接口）清洗题号
        
        Returns:
            {
                "question_numbers": [...],
                "removed_items": [...],
                "summary": {...}
            }
        """
        # 准备输入数据
        input_data = {
            "image_meta": preprocessed_data["image_meta"],
            "ocr_items": preprocessed_data["ocr_items"]
        }
        # 离线模式：使用启发式规则进行题号清洗
        if getattr(self, "offline_mode", False):
            if self.logger:
                self.logger.info("[阶段 1 - 本地] 使用启发式规则清洗题号")
            return self._local_stage1_clean_questions(preprocessed_data)
        
        # 调用 Qwen（OpenAI 兼容）API：仅使用文本输入（包含 OCR 与竖线信息）
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": self._get_stage1_prompt(input_data)
                }
            ],
            temperature=0
        )

        # 解析结果
        result_text = response.choices[0].message.content
        result = self._extract_json_from_response(result_text)
        
        return result
    
    def _get_stage1_prompt(self, input_data: Dict) -> str:
        """生成阶段 1 的 Prompt"""
        return f"""# 任务：清洗答题卡题号并估计栏数

你需要从 OCR 识别结果中，筛选出**真正的题号**，并去除重复和无关的候选项。

## 输入数据
```json
{json.dumps(input_data, ensure_ascii=False, indent=2)}
```

## 题号识别规则

### ✅ 什么是题号
1. **格式特征**：
   - 阿拉伯数字 + 标点：`1.` / `1、` / `1）`
   - 带括号：`(1)` / `（1）`
   - 文字形式：`第1题` / `第一题`
   - 罗马数字：`I.` / `II.` / `Ⅰ、`
   - **选择题选项**：`A` / `B` / `C` / `D` 或 `A.` / `B.` / `C.` / `D.`

2. **位置特征**：
   - 通常在每道题的**最左侧**
   - 与题干内容有明显间距
   - 垂直方向上有规律间隔

3. **视觉特征**：
   - 可能加粗或使用特殊字体
   - 与周围文字有明显区分

### ❌ 什么不是题号（需排除）
1. **居中的章节标题**：
   - 例如："第一部分 选择题（1-10）"
   - 特征：x 坐标接近图像中心，周围有大量空白

2. **题干中的数字**：
   - 例如："圆周率是 3.14159"
   - 特征：被其他文字包围，无独立空间

3. **页眉页脚编号**：
   - 例如："第 1 页" / "共 5 页"
   - 特征：y 坐标接近图像顶部或底部边缘

4. **同一栏内横向排列的多个小题**：
   - 例如：`(1)___ (2)___ (3)___ (4)___`
   - 特征：y 坐标接近（±30px），x 坐标递增

5. **同一栏内横向排列的选择题选项（B/C/D等）**：
   - 例如：`A. 选项1   B. 选项2   C. 选项3   D. 选项4`
   - 特征：y 坐标接近（±30px），x 坐标递增

## 去重逻辑（核心）

### Step 1: 自动分栏
- 根据题号的 x 坐标（cx）和整体分布，自动判断是 2 栏还是 3 栏（或其他）
- 输出字段需包含 `column_count`（整数）以及每个题号所属栏的标记

### Step 2: 栏内去重（在每一栏内独立处理）

#### 规则 A：同一题号去重
- **条件**：题号数字相同 **且** y 坐标接近（±30px）
- **操作**：只保留 x 坐标最小（最左边）的那个
- **目的**：去除居中的章节标题

#### 规则 B：同一行小题去重
- **条件**：y 坐标接近（±30px）**但** 题号数字不同
- **操作**：只保留 x 坐标最小（最左边）的那个
- **目的**：去除横向排列的多个小题

#### 规则 C：同一栏内选择题选项去重 ⭐ 重点
- **条件判断**：
  1. 识别到 A/B/C/D（或 A./B./C./D.）
  2. y 坐标接近（±30px）
  3. **同一栏内**（关键！）

- **如何判断"同一栏内"**（视觉判断）：
  - 结合图像，看选项之间是否有**明显的栏分割线**（粗竖线）
  - 如果 A 和 B 之间有粗竖线 → 它们在不同栏，都保留
  - 如果 A/B/C/D 之间只有普通间距 → 它们在同一栏，只保留 A
  - 计算 x 坐标跨度：Δx = x_max - x_min
    * 如果 Δx < 预期栏宽 × 0.8 → 认为在同一栏
    * 如果 Δx > 预期栏宽 × 1.2 → 可能跨栏，都保留

- **操作**：
  - **同一栏内**的 A/B/C/D → 只保留最左边的（通常是 A）
  - **跨栏**的选项 → 按栏独立去重

### Step 3: 视觉验证
在执行上述规则时，请结合图像进行验证：
- 保留的题号是否在题干最左侧？
- 删除的题号是否确实是重复/小题/选项？
- 是否有明显遗漏的题号？

## 输出格式

返回一个 JSON 对象（只输出 JSON，不要其他解释）：

```json
{{
  "question_numbers": [
    {{
      "num": 1,
      "raw_text": "1.",
      "cx": 100.0,
      "cy": 200.0,
      "box": [[100, 200], [130, 200], [130, 230], [100, 230]],
      "column_index": 0,
      "item_type": "question_number",
      "reasoning": "第一栏第一题，位置正常"
    }}
  ],
  "removed_items": [
    {{
      "raw_text": "B.",
      "cx": 400.0,
      "cy": 405.0,
      "reason": "选择题选项，与 A 同栏同行，只保留最左边的 A"
    }}
  ],
  "summary": {{
    "total_found": 45,
    "total_removed": 12,
    "final_count": 33,
    "columns_detected": 2
  }}
}}
```

**item_type 说明**：
- `"question_number"` - 题号
- `"choice_option"` - 选择题选项（A/B/C/D）
- `"sub_question"` - 小题编号

### 输出 JSON 要求
- `question_numbers`: 清洗后题号列表，包含文本、坐标、所属栏标签
- `removed_items`: 被去重或排除的项（含原因）
- `summary`: 包含 `final_count`、`column_count`、判定依据的简要说明

请开始分析并输出 JSON 结果。"""
    
    # ==================== 阶段 2: 计算栏边界 ====================
    
    def stage2_calculate_boundaries(
        self, 
        image_path: str, 
        preprocessed_data: Dict,
        question_numbers: Dict
    ) -> Dict:
        """
        阶段 2: 使用 Qwen（OpenAI 兼容接口）计算栏边界
        
        Returns:
            {
                "columns": [
                    {"index": 0, "x_left": 0, "x_right": 720},
                    ...
                ]
            }
        """
        # 准备输入数据
        input_data = {
            "image_meta": preprocessed_data["image_meta"],
            "question_numbers": question_numbers["question_numbers"],
            "vertical_lines": preprocessed_data["vertical_lines"]
        }
        # 离线模式：依据竖线与图像宽度计算栏边界
        if getattr(self, "offline_mode", False):
            if self.logger:
                self.logger.info("[阶段 2 - 本地] 使用竖线启发式计算栏边界")
            return self._local_stage2_calculate_boundaries(preprocessed_data, question_numbers)
        
        # 调用 Qwen（OpenAI 兼容）API：仅使用文本输入（包含题号与竖线信息）
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": "user",
                    "content": self._get_stage2_prompt(input_data)
                }
            ],
            temperature=0
        )

        # 解析结果
        result_text = response.choices[0].message.content
        result = self._extract_json_from_response(result_text)
        
        return result
    
    def _get_stage2_prompt(self, input_data: Dict) -> str:
        """生成阶段 2 的 Prompt"""
        return f"""# 任务：计算答题卡栏边界并确定栏数

根据题号分布和竖线特征，计算每个大栏的精确分割线位置。

## 输入数据
```json
{json.dumps(input_data, ensure_ascii=False, indent=2)}
```

## 计算规则

### Step 1: 用题号粗分栏
- 根据题号的 cx 坐标进行聚类，自动判断栏数（通常为 2 或 3）
- 每栏的题号应该 cx 接近

### Step 2: 计算每栏的分割线

#### 对于第 i 栏（i ≥ 2）：

1. **找到该栏最左题号的 x 坐标**：`x_q_min`

2. **在 x_q_min 左侧搜索最近的长竖线**：
   - 长竖线定义：`length_ratio > 0.6`（高度 > 图像高度的 60%）
   - 搜索范围：`[x_q_min - 200, x_q_min - 10]`

3. **根据竖线情况确定分割线**：
   - **情况 A**：找到两根相距 < 20px 的长竖线（装订线）
     * 分割线 = 两线的中点
     * 例如：x1=715, x2=725 → 分割线 = 720
   
   - **情况 B**：只有单根长竖线
     * 分割线 = 该竖线的 x 坐标
     * 例如：x=720 → 分割线 = 720
   
   - **情况 C**：左侧没有长竖线（估算）
     * 估算栏宽 = 图像宽度 / expected_column_count
     * 分割线 = (i - 1) × 估算栏宽
     * 例如：宽 2160px，3 栏 → 估算栏宽 = 720
     * 第 2 栏分割线 = 1 × 720 = 720

#### 对于第 1 栏：
- `x_left = 0` 或 最左侧的长竖线（如果有）
- `x_right = 第 2 栏的 x_left - 1`

#### 对于最后一栏：
- `x_left = 前一栏的 x_right + 1`
- `x_right = 图像宽度 - 1`

### Step 3: 边界衔接
- 相邻栏的边界必须衔接：`x_right[i] + 1 = x_left[i+1]`
- 避免重叠或间隙

### Step 4: 视觉验证
结合图像检查：
- 分割线是否在明显的栏分界处？
- 是否有题号或文字被错误切断？
- 竖线是否真的是栏分隔线（而非表格内小线）？

## 输出格式

返回一个 JSON 对象（只输出 JSON，不要其他解释）：

```json
{{
  "column_count": 2,
  "columns": [
    {{
      "index": 0,
      "x_left": 0,
      "x_right": 720,
      "source_type": "estimated",
      "reasoning": "第一栏，左边界为 0，右边界使用第二栏的左边界"
    }},
    {{
      "index": 1,
      "x_left": 721,
      "x_right": 1440,
      "source_type": "double_line",
      "reference_lines": [715, 725],
      "reasoning": "在 x=721 附近找到两根长竖线（x=715 和 x=725），取中点作为分割线"
    }}
  ],
  "summary": {{
    "total_columns": 2,
    "image_width": 2160,
    "average_column_width": 720
  }}
}}
```

**source_type 说明**：
- `"double_line"` - 使用双竖线的中点
- `"single_line"` - 使用单根竖线
- `"estimated"` - 估算值（无竖线）

请开始分析并输出 JSON 结果。"""

    # ==================== 本地离线模式实现 ====================
    def _local_stage1_clean_questions(self, preprocessed_data: Dict) -> Dict:
        """本地离线模式：基于 OCR 文本与规则，清洗题号并生成摘要。

        规则：匹配题号样式（数字+标点、括号、中文“第X题”、罗马数字、选项A-D）。
        当 OCR 为空时，返回空列表与摘要。
        """
        import re
        items = preprocessed_data.get("ocr_items", []) or []
        kept = []
        removed = []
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
        summary = {
            "final_count": len(kept),
            "column_count": None,
            "note": "本地模式：按规则匹配题号；仅供离线流程使用",
        }
        return {
            "question_numbers": kept,
            "removed_items": removed,
            "summary": summary,
        }

    def _local_stage2_calculate_boundaries(self, preprocessed_data: Dict, question_numbers: Dict) -> Dict:
        """本地离线模式：依据竖线与图像宽度计算栏边界。

        策略：
        - 选择 length_ratio 较大的竖线作为分隔线；若不存在，使用均匀分隔（默认3栏）。
        - 边界 edges = [0] + 分隔线x + [width]，每相邻 edge 构成一栏。
        """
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
            columns.append({
                "index": idx,
                "x_left": x_left,
                "x_right": x_right,
            })
        return {"columns": columns}
    
    # ==================== 阶段 3: 裁剪图像 ====================
    
    def stage3_crop_columns(
        self, 
        image_path: str, 
        columns: Dict, 
        output_dir: str
    ) -> List[str]:
        """
        阶段 3: 根据栏边界裁剪图像
        
        Returns:
            裁剪后的图像文件路径列表
        """
        img = cv2.imread(image_path)
        h, w = img.shape[:2]
        
        cropped_files = []
        output_path = Path(output_dir)
        
        for col in columns['columns']:
            idx = col['index']
            x1 = max(0, int(col['x_left']))
            x2 = min(w, int(col['x_right']) + 1)  # +1 因为切片是左闭右开
            
            # 裁剪
            col_img = img[:, x1:x2]
            
            # 保存
            filename = f"column_{idx}.png"
            filepath = output_path / filename
            cv2.imwrite(str(filepath), col_img)
            
            cropped_files.append(str(filepath))
            print(f"    保存: {filename} (宽度: {x2-x1}px)")
        
        return cropped_files
    
    # ==================== 工具函数 ====================
    
    def _extract_json_from_response(self, text: str) -> Dict:
        """从模型响应文本中提取 JSON"""
        import re
        
        # 尝试提取 markdown 代码块中的 JSON
        json_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        
        # 尝试提取普通代码块
        code_match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
        if code_match:
            return json.loads(code_match.group(1))
        
        # 直接解析整个文本
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 如果失败，尝试找到第一个 { 和最后一个 }
            start = text.find('{')
            end = text.rfind('}')
            if start >= 0 and end > start:
                return json.loads(text[start:end+1])
            raise ValueError(f"无法从响应中提取 JSON:\n{text}")

    def _to_native(self, obj):
        """递归将 numpy 类型转换为 Python 原生类型，确保可 JSON 序列化"""
        import numpy as np
        if isinstance(obj, dict):
            return {self._to_native(k): self._to_native(v) for k, v in obj.items()}
        elif isinstance(obj, (list, tuple)):
            return [self._to_native(v) for v in obj]
        elif isinstance(obj, (np.generic,)):
            return obj.item()
        else:
            return obj


def main():
    """主函数示例（保持原用法）"""
    import argparse

    # 加载 .env（可选）
    for env_path in [Path(__file__).resolve().parent / ".env", Path.cwd() / ".env"]:
        if env_path.exists():
            try:
                for line in env_path.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if not line or line.startswith("#"):
                        continue
                    if "=" in line:
                        if "#" in line:
                            line = line.split("#", 1)[0].strip()
                        key, val = line.split("=", 1)
                        key = key.strip()
                        val = val.strip().strip('"').strip("'")
                        if key and val and not os.environ.get(key):
                            os.environ[key] = val
                if os.environ.get('MODEL_NAME') and not os.environ.get('MODEL'):
                    os.environ['MODEL'] = os.environ['MODEL_NAME']
            except Exception:
                pass

    parser = argparse.ArgumentParser(description="答题卡栏分割系统")
    parser.add_argument("image", help="输入图片路径")
    parser.add_argument("--api-key", default=os.environ.get('QWEN_API_KEY'), help="Qwen API Key（默认取环境变量 QWEN_API_KEY）")
    parser.add_argument("--output", default="./output", help="输出目录（默认 ./output）")
    parser.add_argument("--base-url", default=os.environ.get('QWEN_API_BASE_URL'), help="OpenAI 兼容 Base URL（默认取环境变量 QWEN_API_BASE_URL）")
    parser.add_argument("--model", default=os.environ.get('MODEL') or os.environ.get('MODEL_NAME') or 'qwen3-235b-a22b', help="模型名称（默认取环境变量 MODEL/MODEL_NAME 或 qwen3-235b-a22b）")
    parser.add_argument("--ocr-backend", choices=["auto", "predict", "ocr", "safe-ocr"], default="auto", help="OCR 后端（auto|predict|ocr|safe-ocr）。Windows 建议使用 safe-ocr 保证稳定性。")

    args = parser.parse_args()
    if not args.api_key:
        raise SystemExit("错误：未提供 QWEN_API_KEY（请通过 --api-key 或设置环境变量 QWEN_API_KEY）")

    splitter = AnswerSheetSplitter(
        api_key=args.api_key,
        expected_columns=None,
        base_url=args.base_url,
        model=args.model,
        ocr_backend=args.ocr_backend,
    )
    result = splitter.process(args.image, args.output)

    print("\n处理结果：")
    print(f"  - 预处理数据: {args.output}/stage0_preprocessed.json")
    print(f"  - 题号清洗结果: {args.output}/stage1_questions.json")
    print(f"  - 栏边界数据: {args.output}/stage2_columns.json")
    print(f"  - 裁剪图像: {', '.join([Path(f).name for f in result['cropped_files']])}")


if __name__ == "__main__":
    main()
