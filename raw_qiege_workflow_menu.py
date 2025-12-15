#!/usr/bin/env python3
import os
import sys
import json
import shutil
import re
import time
from pathlib import Path
from datetime import datetime

sys.path.insert(0, str(Path(__file__).parent))

try:
    import config
except Exception:
    config = None

from core.utils import setup_logger, Checkpointer
from qiegecore_parse_monitor import ParseMonitor
from qiegecore_prompt_generator import PromptGenerator
from qiegecore_llm_service import LLMService
from qiegecore_rule_executor import RuleExecutor
from qiegecore_visualizer import Visualizer
from qiegecore_finalizer import Finalizer

try:
    from qiegecore_ai_visualizer import AIVisualizer
except ImportError:
    AIVisualizer = None


class RawQiegeWorkflowMenu:
    def __init__(self):
        self.base_dir = Path(__file__).parent
        self.raw_data_dir = self.base_dir / "qiegecore" / "raw-qiege" / "raw-qiege-data"
        self.raw_result_dir = self.base_dir / "qiegecore" / "raw-qiege" / "raw-qiege-result"
        self.raw_data_dir.mkdir(parents=True, exist_ok=True)
        self.raw_result_dir.mkdir(parents=True, exist_ok=True)
        self.start_time = None

    def _now(self):
        return datetime.now().strftime("%Y%m%d_%H%M%S")
    
    def _timestamp(self):
        """返回格式化的时间戳 [HH:MM:SS]"""
        return f"[{datetime.now().strftime('%H:%M:%S')}]"
    
    def _print_header(self, text: str):
        """打印标题横幅"""
        print("\n" + "=" * 80)
        print(f"{self._timestamp()} {text}")
        print("=" * 80)
    
    def _print_section(self, text: str):
        """打印章节分隔线"""
        print("\n" + "-" * 80)
        print(text)
        print("-" * 80)
    
    def _print_success(self, text: str, indent: int = 2):
        """打印成功信息"""
        print(f"{' ' * indent}✓ {text}")
    
    def _print_error(self, text: str, indent: int = 2):
        """打印错误信息"""
        print(f"{' ' * indent}✗ {text}")
    
    def _print_info(self, text: str, indent: int = 2):
        """打印一般信息"""
        print(f"{' ' * indent}{text}")
    
    def _format_size(self, size_bytes: int) -> str:
        """格式化文件大小"""
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        else:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
    
    def _format_duration(self, seconds: float) -> str:
        """格式化时长"""
        if seconds < 60:
            return f"{seconds:.0f}秒"
        else:
            mins = int(seconds // 60)
            secs = int(seconds % 60)
            return f"{mins}分{secs}秒"

    def _ensure_output_structure(self, root: Path):
        subdirs = {
            "logs": root / "logs",
            "ocr": root / "2_ocr_results",
            "layout": root / "2_layout_results",
            "merged": root / "2_merged_results",
            "prompts_a": root / "12_full_prompts_a",
            "prompts_b": root / "13_full_prompts_b",
            "prompts_c": root / "14_full_prompts_c",
            "stage_a_results": root / "4_stage_a_results",
            "stage_b_results": root / "6_stage_b_results",
            "stage_c_results": root / "8_stage_c_results",
            "chunks": root / "9_rule_system_results",
            "final_templates": root / "10_final_templates",
            "viz": root / "11_visualizations",
        }
        for p in subdirs.values():
            p.mkdir(parents=True, exist_ok=True)
        return subdirs

    def _latest(self, d: Path, pattern: str = "*.json") -> Path:
        files = list(d.glob(pattern))
        if not files:
            return None
        return max(files, key=lambda p: p.stat().st_mtime)
    
    def _load_json(self, file_path: Path) -> dict:
        """加载JSON文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None
    
    def _extract_ocr_from_prompt(self, prompt_text: str) -> dict:
        """从prompt文本中提取OCR数据"""
        try:
            idx = prompt_text.find("{")
            if idx == -1:
                return None
            start_candidates = []
            for key in ['"ocr_items"', '"kept_items"', '"image_meta"']:
                k = prompt_text.find(key)
                if k != -1:
                    start_candidates.append(k)
            if start_candidates:
                anchor = min(start_candidates)
                idx = prompt_text.rfind("{", 0, anchor + 1)
                if idx == -1:
                    idx = prompt_text.find("{")
            depth = 0
            end = None
            for i in range(idx, len(prompt_text)):
                c = prompt_text[i]
                if c == "{":
                    depth += 1
                elif c == "}":
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            if end is None:
                return None
            block = prompt_text[idx:end]
            data = json.loads(block)
            return data
        except Exception:
            return None
    
    def _resolve_image_path(self, prompt_file: Path, dirs: dict) -> Path:
        """解析图片路径"""
        try:
            # 尝试从prompt文件读取
            with open(prompt_file, 'r', encoding='utf-8') as f:
                prompt_text = f.read()
            m = re.search(r'"source"\s*:\s*"([^"]+)"', prompt_text)
            if not m:
                m = re.search(r'"path"\s*:\s*"([^"]+)"', prompt_text)
            if m:
                fn = Path(m.group(1)).name
                for cand_dir in [self.raw_data_dir, self.base_dir / "qiegecore" / "1_images"]:
                    candidate = cand_dir / fn
                    if candidate.exists():
                        return candidate
        except Exception:
            pass
        
        # 尝试从merged文件获取
        try:
            latest_merged = self._latest(dirs.get("merged"))
            if latest_merged:
                data = self._load_json(latest_merged)
                if data:
                    src = data.get("image_meta", {}).get("source") or data.get("image_meta", {}).get("path")
                    if src:
                        fn = Path(src).name
                        for cand_dir in [self.raw_data_dir, self.base_dir / "qiegecore" / "1_images"]:
                            candidate = cand_dir / fn
                            if candidate.exists():
                                return candidate
        except Exception:
            pass
        
        return None

    def _process_parse(self, image_path: Path, dirs: dict, logger):
        """OCR解析与横线合并，并生成可视化图片"""
        self._print_section(f"{self._timestamp()} [阶段0] OCR解析与横线合并")
        
        print(f"{self._timestamp()} 正在进行OCR识别...")
        monitor = ParseMonitor(
            images_dir=str(self.raw_data_dir),
            ocr_output_dir=str(dirs["ocr"]),
            layout_output_dir=str(dirs["layout"]),
            merged_output_dir=str(dirs["merged"]),
            interval=60
        )
        ok = monitor.process_image(image_path)
        
        if not ok:
            self._print_error("OCR处理失败")
            return False
        
        # 生成可视化
        try:
            visualizer = Visualizer(
                images_dir=str(self.raw_data_dir),
                ocr_dir=str(dirs["ocr"]),
                layout_dir=str(dirs["layout"]),
                merged_dir=str(dirs["merged"]),
                stage_b_dir=str(dirs["stage_b_results"]),
                chunks_dir=str(dirs["chunks"]),
                templates_dir=str(dirs["final_templates"]),
                output_dir=str(dirs["viz"]),
                interval=10
            )
            
            # OCR可视化
            latest_ocr = self._latest(dirs["ocr"])
            if latest_ocr:
                if visualizer.visualize_ocr(latest_ocr):
                    ocr_data = self._load_json(latest_ocr)
                    item_count = len(ocr_data.get("ocr_items", [])) if ocr_data else 0
                    self._print_success(f"OCR完成 (识别到 {item_count} 个文本块)")
                    viz_path = dirs["viz"] / "ocr_overlay" / f"{latest_ocr.stem}_ocr_vis.png"
                    if viz_path.exists():
                        self._print_info(f"OCR可视化: {viz_path.relative_to(dirs['viz'].parent)}", 4)
            
            # 横线可视化
            latest_layout = self._latest(dirs["layout"])
            if latest_layout:
                if visualizer.visualize_lines(latest_layout):
                    layout_data = self._load_json(latest_layout)
                    line_count = len(layout_data.get("horizontal_lines", [])) if layout_data else 0
                    self._print_success(f"横线检测完成 (检测到 {line_count} 条横线)")
                    viz_path = dirs["viz"] / "lines_overlay" / f"{latest_layout.stem}_lines_vis.png"
                    if viz_path.exists():
                        self._print_info(f"横线可视化: {viz_path.relative_to(dirs['viz'].parent)}", 4)
            
            # 合并可视化
            latest_merged = self._latest(dirs["merged"])
            if latest_merged:
                if visualizer.visualize_merged(latest_merged):
                    self._print_success("合并完成")
                    viz_path = dirs["viz"] / "merged_overlay" / f"{latest_merged.stem}_merged_vis.png"
                    if viz_path.exists():
                        self._print_info(f"合并可视化: {viz_path.relative_to(dirs['viz'].parent)}", 4)
        except Exception as e:
            self._print_error(f"可视化生成失败: {e}")
        
        return ok

    def _generate_prompts_a(self, dirs: dict) -> Path:
        print(f"{self._timestamp()} 生成阶段A提示词...")
        gen = PromptGenerator(
            merged_dir=str(dirs["merged"]),
            stage_a_results_dir=str(dirs["stage_a_results"]),
            stage_b_results_dir=str(dirs["stage_b_results"]),
            rule_system_results_dir=str(dirs["chunks"]),
            prompts_a_output=str(dirs["prompts_a"]),
            prompts_b_output=str(dirs["prompts_b"]),
            prompts_c_output=str(dirs["prompts_c"]),
            interval=10
        )
        merged = self._latest(dirs["merged"])
        if not merged:
            self._print_error("未找到merged文件", 2)
            return None
        ok = gen.generate_stage_a_prompt(merged)
        if not ok:
            self._print_error("生成提示词失败", 2)
            return None
        prompt_file = self._latest(dirs["prompts_a"], "*.txt")
        if prompt_file:
            size = prompt_file.stat().st_size
            self._print_success(f"提示词已生成 ({self._format_size(size)})")
        return prompt_file

    def _generate_prompts_b(self, dirs: dict) -> Path:
        print(f"{self._timestamp()} 生成阶段B提示词...")
        gen = PromptGenerator(
            merged_dir=str(dirs["merged"]),
            stage_a_results_dir=str(dirs["stage_a_results"]),
            stage_b_results_dir=str(dirs["stage_b_results"]),
            rule_system_results_dir=str(dirs["chunks"]),
            prompts_a_output=str(dirs["prompts_a"]),
            prompts_b_output=str(dirs["prompts_b"]),
            prompts_c_output=str(dirs["prompts_c"]),
            interval=10
        )
        merged = self._latest(dirs["merged"])
        stage_a = self._latest(dirs["stage_a_results"])
        if not merged or not stage_a:
            self._print_error("未找到必要的输入文件", 2)
            return None
        ok = gen.generate_stage_b_prompt(merged, stage_a)
        if not ok:
            self._print_error("生成提示词失败", 2)
            return None
        prompt_file = self._latest(dirs["prompts_b"], "*.txt")
        if prompt_file:
            size = prompt_file.stat().st_size
            self._print_success(f"提示词已生成 ({self._format_size(size)})")
        return prompt_file

    def _generate_prompts_c(self, dirs: dict) -> Path:
        print(f"{self._timestamp()} 生成阶段C提示词...")
        gen = PromptGenerator(
            merged_dir=str(dirs["merged"]),
            stage_a_results_dir=str(dirs["stage_a_results"]),
            stage_b_results_dir=str(dirs["stage_b_results"]),
            rule_system_results_dir=str(dirs["chunks"]),
            prompts_a_output=str(dirs["prompts_a"]),
            prompts_b_output=str(dirs["prompts_b"]),
            prompts_c_output=str(dirs["prompts_c"]),
            interval=10
        )
        chunks = self._latest(dirs["chunks"])
        if not chunks:
            self._print_error("未找到chunks文件", 2)
            return None
        ok = gen.generate_stage_c_prompt(chunks)
        if not ok:
            self._print_error("生成提示词失败", 2)
            return None
        prompt_file = self._latest(dirs["prompts_c"], "*.txt")
        if prompt_file:
            size = prompt_file.stat().st_size
            self._print_success(f"提示词已生成 ({self._format_size(size)})")
        return prompt_file

    def _call_llm(self, stage: str, prompt_file: Path, dirs: dict):
        """调用大模型并生成AI处理前后对比可视化"""
        stage_names = {"stage_a": "阶段A (保留/删除/修正)", "stage_b": "阶段B (语义标注)", "stage_c": "阶段C (最终结构)"}
        stage_num = {"stage_a": "1", "stage_b": "2", "stage_c": "4"}
        
        self._print_section(f"{self._timestamp()} [阶段{stage_num[stage]}] {stage_names[stage]}")
        
        service = LLMService()
        if stage == "stage_a":
            base = self.base_dir / "qiegecore" / "4_stage_a_results"
            dest = dirs["stage_a_results"]
        elif stage == "stage_b":
            base = self.base_dir / "qiegecore" / "6_stage_b_results"
            dest = dirs["stage_b_results"]
        else:
            base = self.base_dir / "qiegecore" / "8_stage_c_results"
            dest = dirs["stage_c_results"]
        
        # 显示提示词信息
        if prompt_file and prompt_file.exists():
            size = prompt_file.stat().st_size
            print(f"{self._timestamp()} 提示词文件: {prompt_file.name} ({self._format_size(size)})")
        
        print(f"{self._timestamp()} 调用千问API...")
        before = set(base.glob("*.json"))
        ok, msg = service.process_prompt(prompt_file, stage)
        after = set(base.glob("*.json"))
        created = list(after - before)
        
        result_file = None
        if ok and created:
            for p in created:
                shutil.copy2(str(p), str(dest / p.name))
                result_file = dest / p.name
            self._print_success(f"API响应已收到")
            if result_file:
                self._print_info(f"结果已保存: {result_file.name}", 4)
        else:
            self._print_error(f"API调用失败: {msg}")
            return ok
        
        # 生成AI可视化
        if AIVisualizer and result_file and result_file.exists():
            try:
                ai_viz = AIVisualizer(output_root=dirs["viz"])
                
                # 解析图片路径
                image_path = self._resolve_image_path(prompt_file, dirs)
                if not image_path:
                    self._print_error("无法找到对应图片，跳过可视化", 4)
                    return ok
                
                # 读取prompt获取OCR数据
                with open(prompt_file, 'r', encoding='utf-8') as f:
                    prompt_text = f.read()
                ocr_data = self._extract_ocr_from_prompt(prompt_text)
                
                # 读取结果数据
                result_data = self._load_json(result_file)
                if not result_data:
                    self._print_error("无法读取结果文件，跳过可视化", 4)
                    return ok
                
                base_name = prompt_file.stem
                
                # 生成可视化图片
                before_path = ai_viz.visualize_before_ai(image_path, ocr_data, stage, base_name)
                after_path = ai_viz.visualize_after_ai(image_path, result_data, stage, base_name, ocr_data)
                compare_path = ai_viz.visualize_comparison(ocr_data, result_data, image_path, stage, base_name)
                
                if before_path or after_path or compare_path:
                    self._print_success(f"{stage_names[stage]}可视化已生成:")
                    if before_path:
                        self._print_info(f"处理前: {before_path.relative_to(dirs['viz'])}", 6)
                    if after_path:
                        # 显示统计信息
                        if stage == "stage_a":
                            kept = len(result_data.get("kept_items", []))
                            deleted = len(result_data.get("deleted_items", []))
                            fixed = len(result_data.get("fixed_blocks", []))
                            self._print_info(f"处理后: {after_path.relative_to(dirs['viz'])} (保留:{kept} 删除:{deleted} 修正:{fixed})", 6)
                        elif stage == "stage_b":
                            anns = len(result_data.get("semantic_annotations", []))
                            self._print_info(f"处理后: {after_path.relative_to(dirs['viz'])} (语义标注:{anns})", 6)
                        elif stage == "stage_c":
                            chunks = len(result_data.get("chunks", []))
                            self._print_info(f"处理后: {after_path.relative_to(dirs['viz'])} (chunks:{chunks})", 6)
                        else:
                            self._print_info(f"处理后: {after_path.relative_to(dirs['viz'])}", 6)
                    if compare_path:
                        self._print_info(f"对比图: {compare_path.relative_to(dirs['viz'])}", 6)
            except Exception as e:
                self._print_error(f"AI可视化生成失败: {e}", 4)
        
        return ok

    def _run_rule(self, dirs: dict) -> Path:
        """执行规则系统并生成chunks可视化"""
        self._print_section(f"{self._timestamp()} [阶段3] 规则系统分块")
        
        merged = self._latest(dirs["merged"])
        stage_b = self._latest(dirs["stage_b_results"])
        if not merged or not stage_b:
            self._print_error("未找到必要的输入文件")
            return None
        
        print(f"{self._timestamp()} 正在执行规则系统...")
        exe = RuleExecutor(
            merged_dir=str(dirs["merged"]),
            stage_b_results_dir=str(dirs["stage_b_results"]),
            output_dir=str(dirs["chunks"]),
            interval=10
        )
        ok = exe.execute_rule_system(merged, stage_b)
        
        if not ok:
            self._print_error("规则系统执行失败")
            return None
        
        chunks_file = self._latest(dirs["chunks"])
        if not chunks_file:
            self._print_error("未生成chunks文件")
            return None
        
        # 读取chunks数据
        chunks_data = self._load_json(chunks_file)
        if chunks_data:
            chunk_count = len(chunks_data.get("chunks", []))
            self._print_success(f"规则系统执行完成 (生成 {chunk_count} 个chunks)")
            self._print_info(f"Chunks文件: {chunks_file.name}", 4)
        
        # 生成chunks可视化
        try:
            visualizer = Visualizer(
                images_dir=str(self.raw_data_dir),
                ocr_dir=str(dirs["ocr"]),
                layout_dir=str(dirs["layout"]),
                merged_dir=str(dirs["merged"]),
                stage_b_dir=str(dirs["stage_b_results"]),
                chunks_dir=str(dirs["chunks"]),
                templates_dir=str(dirs["final_templates"]),
                output_dir=str(dirs["viz"]),
                interval=10
            )
            
            if visualizer.visualize_chunks(chunks_file):
                viz_path = dirs["viz"] / "chunks_overlay" / f"{chunks_file.stem}_chunks_vis.png"
                if viz_path.exists():
                    self._print_success("Chunks可视化已生成")
                    self._print_info(f"可视化图片: {viz_path.relative_to(dirs['viz'].parent)}", 4)
        except Exception as e:
            self._print_error(f"Chunks可视化生成失败: {e}", 4)
        
        return chunks_file

    def _finalize(self, dirs: dict) -> Path:
        """生成最终模板"""
        self._print_section(f"{self._timestamp()} [阶段6] 生成最终模板")
        
        chunks = self._latest(dirs["chunks"])
        if not chunks:
            self._print_error("未找到chunks文件")
            return None
        
        stage_c = self._latest(dirs["stage_c_results"])
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = dirs["final_templates"] / f"{chunks.stem}_template_{ts}.json"
        
        print(f"{self._timestamp()} 正在生成最终模板...")
        fin = Finalizer()
        ok = fin.process(chunks_file=chunks, stage_c_file=stage_c, output_file=out)
        
        if ok and out.exists():
            size = out.stat().st_size
            self._print_success(f"最终模板已生成 ({self._format_size(size)})")
            self._print_info(f"模板文件: {out.relative_to(dirs['final_templates'].parent)}", 4)
            return out
        else:
            self._print_error("最终模板生成失败")
            return None

    def _visualize(self, dirs: dict):
        """生成所有可视化图片并输出文件列表"""
        viz = Visualizer(
            images_dir=str(self.raw_data_dir),
            ocr_dir=str(dirs["ocr"]),
            layout_dir=str(dirs["layout"]),
            merged_dir=str(dirs["merged"]),
            stage_b_dir=str(dirs["stage_b_results"]),
            chunks_dir=str(dirs["chunks"]),
            templates_dir=str(dirs["final_templates"]),
            output_dir=str(dirs["viz"]),
            interval=10
        )
        viz.check_and_visualize()
        
        # 输出生成的可视化文件列表
        self._print_section(f"{self._timestamp()} [阶段5] 可视化文件汇总")
        
        viz_root = dirs["viz"]
        viz_dirs = {
            "OCR识别": viz_root / "ocr_overlay",
            "横线检测": viz_root / "lines_overlay",
            "合并叠加": viz_root / "merged_overlay",
            "阶段A-处理前": viz_root / "ai_stage_a_before",
            "阶段A-处理后": viz_root / "ai_stage_a_after",
            "阶段A-对比": viz_root / "ai_stage_a_compare",
            "阶段B-处理前": viz_root / "ai_stage_b_before",
            "阶段B-处理后": viz_root / "ai_stage_b_after",
            "阶段B-对比": viz_root / "ai_stage_b_compare",
            "Chunks分块": viz_root / "chunks_overlay",
            "阶段C-处理前": viz_root / "ai_stage_c_before",
            "阶段C-处理后": viz_root / "ai_stage_c_after",
            "阶段C-对比": viz_root / "ai_stage_c_compare",
        }
        
        for name, viz_dir in viz_dirs.items():
            if viz_dir.exists():
                files = list(viz_dir.glob("*.png"))
                if files:
                    self._print_success(f"{name}: {len(files)} 张图片")
                    self._print_info(f"目录: {viz_dir.relative_to(viz_root.parent)}", 4)

    def _choose_image(self):
        images = [p for p in self.raw_data_dir.glob("*") if p.suffix.lower() in [".png", ".jpg", ".jpeg", ".bmp"]]
        images.sort(key=lambda p: p.name.lower())
        if not images:
            print("\n未找到图片，请先放入 qiegecore\\raw-qiege\\raw-qiege-data")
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

    def _choose_stop_step(self):
        print("\n选择执行到的阶段：")
        print("[0] 仅解析（OCR+横线合并）")
        print("[1] 至阶段A（生成并调用A）")
        print("[2] 至阶段B（生成并调用B）")
        print("[3] 至规则系统（生成chunks）")
        print("[4] 至阶段C（生成并调用C）")
        print("[5] 生成可视化叠加图")
        print("[6] 生成最终模板")
        s = input("\n请选择: ").strip()
        try:
            v = int(s)
            if v < 0 or v > 6:
                return 6
            return v
        except Exception:
            return 6

    def _run_steps(self, image_path: Path, out_dir: Path, stop_at: int):
        """执行工作流的各个步骤"""
        # 记录开始时间
        self.start_time = time.time()
        
        # 打印流程开始信息
        self._print_header("RAW-QIEGE 自动工作流")
        
        if image_path.exists():
            img_size = image_path.stat().st_size
            print(f"{self._timestamp()} 图片文件: {image_path.name} ({self._format_size(img_size)})")
        print(f"{self._timestamp()} 停止阶段: {stop_at}")
        print(f"{self._timestamp()} 输出目录: {out_dir.relative_to(self.raw_result_dir.parent)}")
        
        # 创建目录结构
        out_dir.mkdir(parents=True, exist_ok=True)
        dirs = self._ensure_output_structure(out_dir)
        logger = setup_logger(out_dir)
        cp = Checkpointer(out_dir, logger=logger)
        cp("process start")
        
        # 记录各阶段状态
        stages_status = {}
        
        # 阶段0: OCR解析
        ok0 = self._process_parse(image_path, dirs, logger)
        stages_status["阶段0-OCR解析"] = ok0
        if not ok0:
            self._print_error("阶段0失败，流程终止")
            self._print_summary(out_dir, stages_status)
            return
        if stop_at <= 0:
            self._visualize(dirs)
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段1: 阶段A处理
        prompt_a = self._generate_prompts_a(dirs)
        if prompt_a:
            ok_a = self._call_llm("stage_a", prompt_a, dirs)
            stages_status["阶段1-阶段A"] = ok_a
        else:
            stages_status["阶段1-阶段A"] = False
        if stop_at <= 1:
            self._visualize(dirs)
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段2: 阶段B处理
        prompt_b = self._generate_prompts_b(dirs)
        if prompt_b:
            ok_b = self._call_llm("stage_b", prompt_b, dirs)
            stages_status["阶段2-阶段B"] = ok_b
        else:
            stages_status["阶段2-阶段B"] = False
        if stop_at <= 2:
            self._visualize(dirs)
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段3: 规则系统
        chunks = self._run_rule(dirs)
        stages_status["阶段3-规则系统"] = chunks is not None
        if stop_at <= 3:
            self._visualize(dirs)
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段4: 阶段C处理
        prompt_c = self._generate_prompts_c(dirs)
        if prompt_c:
            ok_c = self._call_llm("stage_c", prompt_c, dirs)
            stages_status["阶段4-阶段C"] = ok_c
        else:
            stages_status["阶段4-阶段C"] = False
        if stop_at <= 4:
            self._visualize(dirs)
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段5: 可视化
        self._visualize(dirs)
        stages_status["阶段5-可视化"] = True
        if stop_at <= 5:
            self._print_summary(out_dir, stages_status)
            return
        
        # 阶段6: 最终模板
        template = self._finalize(dirs)
        stages_status["阶段6-最终模板"] = template is not None
        
        # 打印总结
        self._print_summary(out_dir, stages_status)
    
    def _print_summary(self, out_dir: Path, stages_status: dict):
        """打印流程总结"""
        # 计算总耗时
        if self.start_time:
            duration = time.time() - self.start_time
            duration_str = self._format_duration(duration)
        else:
            duration_str = "未知"
        
        self._print_header(f"流程完成！总耗时: {duration_str}")
        
        print(f"\n输出目录: {out_dir.relative_to(self.raw_result_dir.parent)}")
        
        # 显示各阶段执行结果
        print(f"\n执行结果:")
        for stage_name, status in stages_status.items():
            if status:
                self._print_success(stage_name)
            else:
                self._print_error(stage_name)
        
        print("\n" + "=" * 80)

    def run(self):
        auto = os.environ.get("RAWQIEGE_AUTO_RUN")
        if auto:
            images = [p for p in self.raw_data_dir.glob("*") if p.suffix.lower() in [".png", ".jpg", ".jpeg", ".bmp"]]
            images.sort(key=lambda p: p.name.lower())
            if not images:
                print("\n未找到图片，请先放入 qiegecore\\raw-qiege\\raw-qiege-data")
                return
            img = images[0]
            stop_at_env = os.environ.get("RAWQIEGE_STOP_AT", "5")
            try:
                stop_at = int(stop_at_env)
            except Exception:
                stop_at = 5
            out_dir = self.raw_result_dir / f"{img.stem}_{self._now()}"
            print(f"\n输出文件夹: {out_dir}")
            self._run_steps(img, out_dir, stop_at)
            print("\n完成")
            return
        while True:
            print("\n" + "=" * 70)
            print("RAW-QIEGE 工作流菜单")
            print("=" * 70)
            print("[1] 从 raw-qiege-data 选择图片并启动新流程")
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
                stop_at = self._choose_stop_step()
                self._run_steps(img, out_dir, stop_at)
                print("\n完成")
                input("\n按回车返回菜单...")
                continue
            if choice == "2":
                existing = self._choose_result_dir()
                if not existing:
                    continue
                stem = existing.name.split("_")[0]
                src_img = None
                for ext in [".png", ".jpg", ".jpeg", ".bmp"]:
                    cand = self.raw_data_dir / f"{stem}{ext}"
                    if cand.exists():
                        src_img = cand
                        break
                if not src_img:
                    print("\n未能自动定位原始图片，请从 raw-qiege-data 手动选择")
                    src_img = self._choose_image()
                    if not src_img:
                        continue
                stop_at = self._choose_stop_step()
                out_dir = self.raw_result_dir / f"{src_img.stem}_{self._now()}"
                print(f"\n输出文件夹: {out_dir}")
                self._run_steps(src_img, out_dir, stop_at)
            print("\n完成")
            input("\n按回车返回菜单...")
            continue
        print("\n无效选择")
if __name__ == "__main__":
    RawQiegeWorkflowMenu().run()
