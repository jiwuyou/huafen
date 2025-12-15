#!/usr/bin/env python3
import os
import sys
import json
import shutil
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

try:
    import config
except Exception:
    config = None

from core.utils import setup_logger, Checkpointer, to_native
from core.visualize import viz_stage0, viz_stage1, viz_stage2, viz_stage3_overview


class RawWorkflowMenu:
    def __init__(self):
        self.base_dir = Path(__file__).parent
        self.raw_data_dir = self.base_dir / "qiegecore" / "raw" / "raw-data"
        self.raw_result_dir = self.base_dir / "qiegecore" / "raw" / "raw-result"
        self.raw_data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_result_dir.mkdir(parents=True, exist_ok=True)

    def _now(self):
        return datetime.now().strftime("%Y%m%d_%H%M%S")

    def _ensure_output_structure(self, root: Path):
        subdirs = {
            "logs": root / "logs",
            "stage0_data": root / "stage0" / "data",
            "stage0_vis": root / "stage0" / "visual",
            "stage1_data": root / "stage1" / "data",
            "stage1_vis": root / "stage1" / "visual",
            "stage2_data": root / "stage2" / "data",
            "stage2_vis": root / "stage2" / "visual",
            "stage3_data": root / "stage3" / "data",
            "stage3_vis": root / "stage3" / "visual",
            "columns": root / "columns",
        }
        for p in subdirs.values():
            p.mkdir(parents=True, exist_ok=True)
        return subdirs

    def _organize_outputs(self, root: Path):
        subs = self._ensure_output_structure(root)
        for fn in ["pipeline.log", "progress.json", "last_checkpoint.txt"]:
            src = root / fn
            if src.exists():
                shutil.move(str(src), str(subs["logs"] / src.name))
        # stage0
        s0_data = root / "stage0_preprocessed.json"
        if s0_data.exists():
            shutil.move(str(s0_data), str(subs["stage0_data"] / s0_data.name))
        for name in ["stage0_original.png", "stage0_ocr_lines.png"]:
            f = root / name
            if f.exists():
                shutil.move(str(f), str(subs["stage0_vis"] / f.name))
        for f in root.glob("stage0_*.png"):
            if f.name not in ["stage0_original.png", "stage0_ocr_lines.png"]:
                shutil.move(str(f), str(subs["stage0_vis"] / f.name))
        # stage1
        s1_data = root / "stage1_questions.json"
        if s1_data.exists():
            shutil.move(str(s1_data), str(subs["stage1_data"] / s1_data.name))
        for name in ["stage1_before_all_ocr.png", "stage1_after_question_numbers.png"]:
            f = root / name
            if f.exists():
                shutil.move(str(f), str(subs["stage1_vis"] / f.name))
        for f in root.glob("stage1_*.png"):
            if f.name not in ["stage1_before_all_ocr.png", "stage1_after_question_numbers.png"]:
                shutil.move(str(f), str(subs["stage1_vis"] / f.name))
        # stage2
        s2_data = root / "stage2_columns.json"
        if s2_data.exists():
            shutil.move(str(s2_data), str(subs["stage2_data"] / s2_data.name))
        for name in ["stage2_columns_overlay.png"]:
            f = root / name
            if f.exists():
                shutil.move(str(f), str(subs["stage2_vis"] / f.name))
        for f in root.glob("stage2_*.png"):
            if f.name not in ["stage2_columns_overlay.png"]:
                shutil.move(str(f), str(subs["stage2_vis"] / f.name))
        # stage3
        for name in ["stage3_overview.png"]:
            f = root / name
            if f.exists():
                shutil.move(str(f), str(subs["stage3_vis"] / f.name))
        for f in root.glob("column_*.png"):
            shutil.move(str(f), str(subs["columns"] / f.name))

    def _build_splitter(self):
        from core.pipeline import AnswerSheetSplitter
        api_key = ""
        base_url = None
        model = None
        if config:
            api_key = getattr(config, "QWEN_API_KEY", "") or ""
            base_url = getattr(config, "QWEN_API_BASE_URL", None)
            model = getattr(config, "MODEL_NAME", None)
        if not api_key:
            api_key = "offline"
        return AnswerSheetSplitter(api_key=api_key, base_url=base_url, model=model)

    def _run_full(self, image_path: Path, root: Path):
        root.mkdir(parents=True, exist_ok=True)
        splitter = self._build_splitter()
        splitter.process(str(image_path), output_dir=str(root))
        self._organize_outputs(root)

    def _run_partial(self, image_path: Path, root: Path, stop_at: int):
        root.mkdir(parents=True, exist_ok=True)
        logger = setup_logger(root)
        cp = Checkpointer(root, logger=logger)
        splitter = self._build_splitter()
        splitter._current_output_dir = str(root)
        splitter._cp = cp
        splitter.logger = logger
        cp("process start")
        preprocessed = splitter.stage0_preprocess(str(image_path))
        with open(root / "stage0_preprocessed.json", "w", encoding="utf-8") as f:
            json.dump(to_native(preprocessed), f, ensure_ascii=False, indent=2)
        try:
            viz_stage0(str(image_path), preprocessed, str(root))
        except Exception:
            pass
        if stop_at <= 0:
            self._organize_outputs(root)
            return
        qn = splitter.stage1_clean_questions(str(image_path), preprocessed)
        with open(root / "stage1_questions.json", "w", encoding="utf-8") as f:
            json.dump(to_native(qn), f, ensure_ascii=False, indent=2)
        try:
            viz_stage1(str(image_path), preprocessed, qn, str(root))
        except Exception:
            pass
        if stop_at <= 1:
            self._organize_outputs(root)
            return
        cols = splitter.stage2_calculate_boundaries(str(image_path), preprocessed, qn)
        with open(root / "stage2_columns.json", "w", encoding="utf-8") as f:
            json.dump(to_native(cols), f, ensure_ascii=False, indent=2)
        try:
            viz_stage2(str(image_path), preprocessed, cols, str(root))
        except Exception:
            pass
        if stop_at <= 2:
            self._organize_outputs(root)
            return
        splitter.stage3_crop_columns(str(image_path), cols, str(root))
        try:
            viz_stage3_overview(str(image_path), cols, str(root))
        except Exception:
            pass
        self._organize_outputs(root)

    def _choose_image(self):
        images = [p for p in self.raw_data_dir.glob("*") if p.suffix.lower() in [".png", ".jpg", ".jpeg", ".bmp"]]
        images.sort(key=lambda p: p.name.lower())
        if not images:
            print("\n未找到图片，请先放入 qiegecore\\raw\\raw-data")
            input("\n按回车返回菜单...")
            return None
        print("\n可用图片：")
        for i, p in enumerate(images, 1):
            print(f"[{i}] {p.name}")
        print("[0] 返回上级")
        s = input("\n请选择: ").strip()
        if s == "0":
            return None
        try:
            idx = int(s)
        except Exception:
            return None
        if idx < 1 or idx > len(images):
            return None
        return images[idx - 1]

    def _choose_result_dir(self):
        dirs = [p for p in self.raw_result_dir.glob("*") if p.is_dir()]
        dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        if not dirs:
            print("\n未找到结果文件夹")
            input("\n按回车返回菜单...")
            return None
        print("\n已有结果文件夹：")
        for i, p in enumerate(dirs[:50], 1):
            ts = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            print(f"[{i}] {p.name}  ({ts})")
        print("[0] 返回上级")
        s = input("\n请选择: ").strip()
        if s == "0":
            return None
        try:
            idx = int(s)
        except Exception:
            return None
        if idx < 1 or idx > len(dirs[:50]):
            return None
        return dirs[idx - 1]

    def _resolve_image_from_result(self, result_dir: Path):
        meta = result_dir / "stage0" / "stage0_preprocessed.json"
        if meta.exists():
            try:
                with open(meta, "r", encoding="utf-8") as f:
                    d = json.load(f)
                p = d.get("image_meta", {}).get("path")
                if p:
                    cand = Path(p)
                    if cand.exists():
                        return cand
                    alt = self.raw_data_dir / Path(p).name
                    if alt.exists():
                        return alt
            except Exception:
                pass
        columns = list((result_dir / "columns").glob("column_0.png"))
        if columns:
            stem = result_dir.name.split("_")[0]
            for ext in [".png", ".jpg", ".jpeg", ".bmp"]:
                cand = self.raw_data_dir / f"{stem}{ext}"
                if cand.exists():
                    return cand
        return None

    def _choose_stop_step(self):
        print("\n选择处理到的阶段：")
        print("[0] 仅阶段0（预处理）")
        print("[1] 至阶段1（清洗题号）")
        print("[2] 至阶段2（计算栏边界）")
        print("[3] 至阶段3（裁剪图像，完整流程）")
        s = input("\n请选择: ").strip()
        try:
            v = int(s)
            if v < 0 or v > 3:
                return 3
            return v
        except Exception:
            return 3

    def run(self):
        while True:
            print("\n" + "=" * 70)
            print("RAW 工作流菜单")
            print("=" * 70)
            print("[1] 从 raw-data 选择图片并启动新流程")
            print("[2] 选择已有结果文件夹并继续流程")
            print("[0] 退出")
            choice = input("\n请选择: ").strip()
            if choice == "0":
                print("\n已退出")
                break
            if choice == "1":
                img = self._choose_image()
                if not img:
                    continue
                out_dir = self.raw_result_dir / f"{img.stem}_{self._now()}"
                print(f"\n输出文件夹: {out_dir}")
                self._run_full(img, out_dir)
                print("\n完成")
                input("\n按回车返回菜单...")
                continue
            if choice == "2":
                existing = self._choose_result_dir()
                if not existing:
                    continue
                src_img = self._resolve_image_from_result(existing)
                if not src_img:
                    print("\n未能自动定位原始图片，请从 raw-data 手动选择")
                    src_img = self._choose_image()
                    if not src_img:
                        continue
                stop_at = self._choose_stop_step()
                out_dir = self.raw_result_dir / f"{src_img.stem}_{self._now()}"
                print(f"\n输出文件夹: {out_dir}")
                self._run_partial(src_img, out_dir, stop_at=stop_at)
                print("\n完成")
                input("\n按回车返回菜单...")
                continue
            print("\n无效选择")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="RAW 工作流菜单/命令行")
    parser.add_argument("--image", help="指定图片路径，直接执行")
    parser.add_argument("--stop", type=int, default=3, help="执行到的阶段（0-3）")
    parser.add_argument("--outdir", help="指定输出目录（默认 raw-result/<stem>_<ts>）")
    parser.add_argument("--mode", choices=["menu", "run"], default="menu", help="运行模式：菜单或直接执行")
    args = parser.parse_args()
    try:
        menu = RawWorkflowMenu()
        if args.mode == "run" and args.image:
            img = Path(args.image)
            if not img.exists():
                print(f"找不到图片: {img}")
                return
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            out_dir = Path(args.outdir) if args.outdir else (menu.raw_result_dir / f"{img.stem}_{ts}")
            stop_at = int(args.stop or 3)
            if stop_at >= 3:
                menu._run_full(img, out_dir)
            else:
                menu._run_partial(img, out_dir, stop_at=stop_at)
            return
        menu.run()
    except KeyboardInterrupt:
        print("\n\n用户中断，退出程序。\n")
    except Exception as e:
        print(f"\n\n发生错误: {e}\n")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

