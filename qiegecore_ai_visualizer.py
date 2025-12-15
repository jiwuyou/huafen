import os
import json
import cv2
import numpy as np
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

try:
    from PIL import Image, ImageDraw, ImageFont
except Exception:
    Image = None
    ImageDraw = None
    ImageFont = None


class AIVisualizer:
    def __init__(self, output_root: Optional[Path] = None):
        base_dir = Path(__file__).parent
        self.output_root = output_root or (base_dir / "qiegecore" / "11_visualizations")
        self.stage_dirs = {
            "stage_a": {
                "before": self.output_root / "ai_stage_a_before",
                "after": self.output_root / "ai_stage_a_after",
                "compare": self.output_root / "ai_stage_a_compare",
            },
            "stage_b": {
                "before": self.output_root / "ai_stage_b_before",
                "after": self.output_root / "ai_stage_b_after",
                "compare": self.output_root / "ai_stage_b_compare",
            },
            "stage_c": {
                "before": self.output_root / "ai_stage_c_before",
                "after": self.output_root / "ai_stage_c_after",
                "compare": self.output_root / "ai_stage_c_compare",
            },
        }
        for s in self.stage_dirs.values():
            for p in s.values():
                p.mkdir(parents=True, exist_ok=True)
        self._last_lookup = {}

    def _load_image(self, image_path: Path) -> Optional[np.ndarray]:
        img = cv2.imread(str(image_path))
        if img is not None:
            return img
        try:
            import numpy as _np
            data = _np.fromfile(str(image_path), dtype=_np.uint8)
            img = cv2.imdecode(data, cv2.IMREAD_COLOR)
        except Exception:
            img = None
        return img

    def _stage_letter(self, stage: str) -> str:
        return {"stage_a": "a", "stage_b": "b", "stage_c": "c"}.get(stage, "x")

    def _load_cn_font(self, size: int):
        if ImageFont is None:
            return None
        candidates = [
            r"C:\Windows\Fonts\msyh.ttc",
            r"C:\Windows\Fonts\msyh.ttf",
            r"C:\Windows\Fonts\simhei.ttf",
            r"C:\Windows\Fonts\simsun.ttc",
            r"C:\Windows\Fonts\SimSun.ttf",
        ]
        for path in candidates:
            if os.path.exists(path):
                try:
                    return ImageFont.truetype(path, size=size)
                except Exception:
                    continue
        try:
            return ImageFont.load_default()
        except Exception:
            return None

    def _draw_text(self, img_bgr: np.ndarray, x: int, y: int, text: str, color: Tuple[int, int, int]):
        if Image is None or ImageDraw is None:
            cv2.putText(img_bgr, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
            return img_bgr
        img_pil = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        font = self._load_cn_font(size=16)
        try:
            if hasattr(draw, "textbbox"):
                bx0, by0, bx1, by1 = draw.textbbox((x, y), text, font=font)
            else:
                w, h = draw.textsize(text, font=font)
                bx0, by0, bx1, by1 = x, y - h, x + w, y
            draw.rectangle((bx0 - 2, by0 - 2, bx1 + 2, by1 + 2), fill=(255, 255, 255))
            draw.text((x, y), text, font=font, fill=(color[2], color[1], color[0]))
        except Exception:
            cv2.putText(img_bgr, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1, cv2.LINE_AA)
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

    def _item_box(self, item: Dict[str, Any]) -> Optional[np.ndarray]:
        if "box" in item and isinstance(item["box"], list) and len(item["box"]) == 4 and isinstance(item["box"][0], list):
            pts = np.array(item["box"], dtype=float)
            return pts
        b = item.get("bbox")
        if isinstance(b, list) and len(b) == 4:
            x1, y1, x2, y2 = map(float, b)
            return np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=float)
        return None

    def _build_lookup(self, ocr_data: Dict[str, Any]) -> Dict[int, Dict[str, Any]]:
        lookup = {}
        items = ocr_data.get("ocr_items") or ocr_data.get("kept_items") or []
        for it in items:
            bid = it.get("block_id")
            if bid is None and "block_id" not in it:
                continue
            lookup[int(bid)] = it
        return lookup

    def visualize_before_ai(self, image_path: Path, ocr_data: Dict[str, Any], stage: str, base_name: str) -> Optional[Path]:
        img = self._load_image(image_path)
        if img is None:
            return None
        vis = img.copy()
        items = ocr_data.get("ocr_items") or ocr_data.get("kept_items") or []
        for it in items:
            box = self._item_box(it)
            if box is None:
                continue
            pts = np.array(box, dtype=np.int32)
            cv2.polylines(vis, [pts], True, (0, 255, 0), 2)
            cx = int(it.get("cx") or np.mean(pts[:, 0]))
            cy = int(it.get("cy") or np.mean(pts[:, 1]))
            t = str(it.get("text", ""))[:20]
            vis = self._draw_text(vis, cx + 5, max(15, cy - 5), t, (0, 180, 0))
        out = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["before"] / f"{base_name}_before.png"
        cv2.imwrite(str(out), vis)
        self._last_lookup = self._build_lookup(ocr_data)
        return out

    def visualize_after_ai(self, image_path: Path, json_data: Dict[str, Any], stage: str, base_name: str, ocr_data: Optional[Dict[str, Any]] = None) -> Optional[Path]:
        img = self._load_image(image_path)
        if img is None:
            return None
        vis = img.copy()
        lookup = self._build_lookup(ocr_data or {"ocr_items": []}) if ocr_data else self._last_lookup
        if stage == "stage_a":
            kept = json_data.get("kept_items") or []
            deleted = json_data.get("deleted_items") or []
            fixed = json_data.get("fixed_blocks") or []
            for it in kept:
                box = self._item_box(it)
                if box is None:
                    continue
                pts = np.array(box, dtype=np.int32)
                cv2.polylines(vis, [pts], True, (255, 0, 0), 2)
            for it in deleted:
                box = self._item_box(it)
                if box is None:
                    continue
                pts = np.array(box, dtype=np.int32)
                x1 = int(np.min(pts[:, 0]))
                y1 = int(np.min(pts[:, 1]))
                x2 = int(np.max(pts[:, 0]))
                y2 = int(np.max(pts[:, 1]))
                cv2.line(vis, (x1, y1), (x2, y2), (0, 0, 255), 2)
                cv2.line(vis, (x1, y2), (x2, y1), (0, 0, 255), 2)
            if fixed and lookup:
                for fb in fixed:
                    bid = fb.get("block_id")
                    if bid is None or int(bid) not in lookup:
                        continue
                    src = lookup[int(bid)]
                    box = self._item_box(src)
                    if box is None:
                        continue
                    pts = np.array(box, dtype=np.int32)
                    cv2.polylines(vis, [pts], True, (255, 0, 0), 2)
                    ft = str(fb.get("fixed_text", ""))[:30]
                    cx = int(np.mean(pts[:, 0]))
                    cy = int(np.mean(pts[:, 1]))
                    vis = self._draw_text(vis, cx + 5, max(15, cy - 5), ft, (255, 0, 0))
        elif stage == "stage_b":
            anns = json_data.get("semantic_annotations") or []
            palette = {
                "big_question": (0, 255, 255),
                "short_answer": (255, 0, 255),
                "blank_filling": (0, 255, 128),
            }
            for ann in anns:
                bid = ann.get("block_id")
                if bid is None or int(bid) not in lookup:
                    continue
                src = lookup[int(bid)]
                box = self._item_box(src)
                if box is None:
                    continue
                color = palette.get(ann.get("semantic_group_type", ""), (200, 200, 0))
                pts = np.array(box, dtype=np.int32)
                cv2.polylines(vis, [pts], True, color, 2)
                label = f"{ann.get('semantic_group_id','')}"
                cx = int(np.mean(pts[:, 0]))
                cy = int(np.mean(pts[:, 1]))
                vis = self._draw_text(vis, cx + 5, max(15, cy - 5), label, color)
        elif stage == "stage_c":
            chunks = json_data.get("chunks") or []
            h, w = vis.shape[:2]
            for ch in chunks:
                region = ch.get("region_norm_0_100", {})
                y_top = int((region.get("y_top", 0) / 100) * h)
                y_bottom = int((region.get("y_bottom", 100) / 100) * h)
                x_left = int((region.get("x_left", 0) / 100) * w)
                x_right = int((region.get("x_right", 100) / 100) * w)
                cv2.rectangle(vis, (x_left, y_top), (x_right, y_bottom), (0, 165, 255), 2)
                label = str(ch.get("chunk_id", ""))
                vis = self._draw_text(vis, x_left + 5, y_top + 20, label, (0, 165, 255))
        out = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["after"] / f"{base_name}_after.png"
        cv2.imwrite(str(out), vis)
        return out

    def visualize_comparison(self, ocr_data: Dict[str, Any], json_data: Dict[str, Any], image_path: Path, stage: str, base_name: str) -> Optional[Path]:
        before_path = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["before"] / f"{base_name}_before.png"
        after_path = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["after"] / f"{base_name}_after.png"
        if not before_path.exists():
            self.visualize_before_ai(image_path, ocr_data, stage, base_name)
        if not after_path.exists():
            self.visualize_after_ai(image_path, json_data, stage, base_name, ocr_data)
        before_img = cv2.imread(str(before_path)) if before_path.exists() else None
        after_img = cv2.imread(str(after_path)) if after_path.exists() else None
        if before_img is None or after_img is None:
            return None
        h1, w1 = before_img.shape[:2]
        h2, w2 = after_img.shape[:2]
        h = max(h1, h2)
        if h1 != h:
            scale = h / h1
            before_img = cv2.resize(before_img, (int(w1 * scale), h))
        if h2 != h:
            scale = h / h2
            after_img = cv2.resize(after_img, (int(w2 * scale), h))
        comp = np.concatenate([before_img, after_img], axis=1)
        info = ""
        if stage == "stage_a":
            k = len(json_data.get("kept_items") or [])
            d = len(json_data.get("deleted_items") or [])
            f = len(json_data.get("fixed_blocks") or [])
            info = f"A: kept={k} deleted={d} fixed={f}"
        elif stage == "stage_b":
            anns = json_data.get("semantic_annotations") or []
            info = f"B: annotations={len(anns)}"
        elif stage == "stage_c":
            chunks = json_data.get("chunks") or []
            info = f"C: chunks={len(chunks)}"
        comp = self._draw_text(comp, 10, 25, info, (0, 0, 0))
        out = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["compare"] / f"{base_name}_compare.png"
        cv2.imwrite(str(out), comp)
        return out

    def save_annotated_json(self, json_data: Dict[str, Any], image_path: Path, stage: str, base_name: str) -> Optional[Path]:
        meta = {
            "stage": stage,
            "image": str(image_path.name),
            "time": Path().stat().st_mtime if Path().exists() else None,
        }
        annotated = {"meta": meta, "data": json_data}
        out = self.stage_dirs.get(stage, self.stage_dirs["stage_a"])["after"] / f"{base_name}_result_with_meta.json"
        try:
            with open(out, "w", encoding="utf-8") as f:
                json.dump(annotated, f, ensure_ascii=False, indent=2)
            return out
        except Exception:
            return None

