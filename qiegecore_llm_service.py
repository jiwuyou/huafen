#!/usr/bin/env python3
"""
大模型服务类：扫描提示词、调用API、保存结果
提供手动调用接口，不做后台监控
"""

import os
import sys
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Tuple

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent))

try:
    from llm.client import LLMClient
    import config
except ImportError:
    print("警告: 无法导入config或llm.client，请确保配置文件存在")
    config = None


class LLMService:
    """大模型服务类 - 手动调用模式"""
    
    def __init__(self):
        """初始化服务"""
        self.base_dir = Path(__file__).parent
        
        # 提示词目录
        self.prompts_a_dir = self.base_dir / "qiegecore" / "12_full_prompts_a"
        self.prompts_b_dir = self.base_dir / "qiegecore" / "13_full_prompts_b"
        self.prompts_c_dir = self.base_dir / "qiegecore" / "14_full_prompts_c"
        
        # 结果目录
        self.results_a_dir = self.base_dir / "qiegecore" / "4_stage_a_results"
        self.results_b_dir = self.base_dir / "qiegecore" / "6_stage_b_results"
        self.results_c_dir = self.base_dir / "qiegecore" / "8_stage_c_results"
        
        # 确保所有目录存在
        for dir_path in [self.prompts_a_dir, self.prompts_b_dir, self.prompts_c_dir,
                          self.results_a_dir, self.results_b_dir, self.results_c_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # 状态文件
        self.state_file = self.base_dir / "qiegecore" / ".llm_service_state.json"
        self.state = self._load_state()
        
        # LLM客户端
        self.client = None
        if config:
            try:
                self.client = LLMClient(
                    api_key=getattr(config, 'QWEN_API_KEY', ''),
                    base_url=getattr(config, 'QWEN_API_BASE_URL', None),
                    model=getattr(config, 'MODEL_NAME', 'qwen3-235b-a22b'),
                    max_retries=getattr(config, 'LLM_MAX_RETRIES', 3),
                    timeout=getattr(config, 'LLM_TIMEOUT', 60),
                    temperature=getattr(config, 'LLM_TEMPERATURE', 0)
                )
            except Exception as e:
                print(f"警告: 初始化LLM客户端失败: {e}")
    
    def _load_state(self) -> Dict:
        """加载状态文件"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        
        return {
            "processed_files": {
                "stage_a": [],
                "stage_b": [],
                "stage_c": []
            },
            "stats": {
                "stage_a": 0,
                "stage_b": 0,
                "stage_c": 0,
                "errors": 0
            },
            "last_processed": None
        }
    
    def _save_state(self):
        """保存状态文件"""
        try:
            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"警告: 保存状态文件失败: {e}")
    
    def scan_pending_prompts(self) -> Dict[str, List[Dict]]:
        """扫描所有待处理的提示词文件
        
        Returns:
            {
                'stage_a': [{'path': Path, 'name': str, 'size': int, 'mtime': float}, ...],
                'stage_b': [...],
                'stage_c': [...]
            }
        """
        result = {
            'stage_a': [],
            'stage_b': [],
            'stage_c': []
        }
        
        # 扫描阶段A
        for file_path in self.prompts_a_dir.glob("*.txt"):
            if str(file_path) not in self.state["processed_files"]["stage_a"]:
                stat = file_path.stat()
                result['stage_a'].append({
                    'path': file_path,
                    'name': file_path.name,
                    'size': stat.st_size,
                    'mtime': stat.st_mtime
                })
        
        # 扫描阶段B
        for file_path in self.prompts_b_dir.glob("*.txt"):
            if str(file_path) not in self.state["processed_files"]["stage_b"]:
                stat = file_path.stat()
                result['stage_b'].append({
                    'path': file_path,
                    'name': file_path.name,
                    'size': stat.st_size,
                    'mtime': stat.st_mtime
                })
        
        # 扫描阶段C
        for file_path in self.prompts_c_dir.glob("*.txt"):
            if str(file_path) not in self.state["processed_files"]["stage_c"]:
                stat = file_path.stat()
                result['stage_c'].append({
                    'path': file_path,
                    'name': file_path.name,
                    'size': stat.st_size,
                    'mtime': stat.st_mtime
                })
        
        # 按时间排序（最新的在前）
        for stage in result:
            result[stage].sort(key=lambda x: x['mtime'], reverse=True)
        
        return result
    
    def process_prompt(self, file_path: Path, stage: str) -> Tuple[bool, str]:
        """处理单个提示词文件
        
        Args:
            file_path: 提示词文件路径
            stage: 阶段名称 ('stage_a', 'stage_b', 'stage_c')
        
        Returns:
            (success, message)
        """
        if not self.client:
            return False, "LLM客户端未初始化，请检查config.py配置"
        
        try:
            # 读取提示词
            print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 读取提示词: {file_path.name}")
            with open(file_path, 'r', encoding='utf-8') as f:
                prompt_text = f.read()
            
            print(f"  提示词大小: {len(prompt_text)} 字符")
            
            image_path = self._resolve_image_path(file_path, prompt_text)
            ocr_data = self._extract_ocr_from_prompt(prompt_text)
            try:
                from qiegecore_ai_visualizer import AIVisualizer
                visualizer = AIVisualizer()
                if image_path and image_path.exists() and ocr_data:
                    visualizer.visualize_before_ai(image_path, ocr_data, stage, file_path.stem)
            except Exception as _:
                pass
            
            # 调用千问API
            print(f"  调用千问API...")
            if image_path and image_path.exists():
                print(f"  使用图片: {image_path.name}")
                response_text = self.client.chat_with_image(prompt_text, str(image_path))
            else:
                print("  未找到对应图片，使用纯文本调用")
                response_text = self.client.chat(prompt_text)
            
            print(f"  收到响应: {len(response_text)} 字符")
            
            # 提取JSON
            print(f"  提取JSON...")
            try:
                json_data = LLMClient.extract_json(response_text)
            except ValueError as e:
                # JSON提取失败，保存原始响应
                error_msg = f"JSON提取失败: {e}"
                print(f"  {error_msg}")
                
                # 保存原始响应用于调试
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                error_file = self._get_result_dir(stage) / f"error_{timestamp}.txt"
                with open(error_file, 'w', encoding='utf-8') as f:
                    f.write(f"原始提示词文件: {file_path}\n")
                    f.write(f"错误信息: {error_msg}\n")
                    f.write(f"\n{'='*60}\n")
                    f.write(f"API响应内容:\n")
                    f.write(f"{'='*60}\n\n")
                    f.write(response_text)
                
                self.state["stats"]["errors"] += 1
                self._save_state()
                
                return False, f"{error_msg}\n原始响应已保存到: {error_file.name}"
            
            # 保存结果
            result_file = self._generate_result_filename(file_path, stage)
            result_path = self._get_result_dir(stage) / result_file
            
            print(f"  保存结果: {result_file}")
            with open(result_path, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            
            try:
                from qiegecore_ai_visualizer import AIVisualizer
                visualizer = AIVisualizer()
                if image_path and image_path.exists():
                    visualizer.visualize_after_ai(image_path, json_data, stage, file_path.stem, ocr_data)
                    if ocr_data:
                        visualizer.visualize_comparison(ocr_data, json_data, image_path, stage, file_path.stem)
            except Exception as _:
                pass
            
            # 更新状态
            self.state["processed_files"][stage].append(str(file_path))
            self.state["stats"][stage] += 1
            self.state["last_processed"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._save_state()
            
            print(f"  ✓ 处理完成")
            return True, f"成功处理并保存到: {result_file}"
            
        except Exception as e:
            error_msg = f"处理失败: {e}"
            print(f"  ✗ {error_msg}")
            
            self.state["stats"]["errors"] += 1
            self._save_state()
            
            return False, error_msg
    
    def _resolve_image_path(self, prompt_file: Path, prompt_text: str) -> Optional[Path]:
        images_dir = self.base_dir / "qiegecore" / "1_images"
        raw_images_dir = self.base_dir / "qiegecore" / "raw-qiege" / "raw-qiege-data"
        try:
            m = re.search(r'"source"\s*:\s*"([^"]+)"', prompt_text)
            if not m:
                m = re.search(r'"path"\s*:\s*"([^"]+)"', prompt_text)
            if m:
                fn = Path(m.group(1)).name
                for cand_dir in (images_dir, raw_images_dir, self.base_dir):
                    candidate = cand_dir / fn
                    if candidate.exists():
                        return candidate
        except Exception:
            pass
        try:
            run_dir = prompt_file.parent.parent
            merged_dir = run_dir / "2_merged_results"
            latest = None
            files = list(merged_dir.glob("*.json"))
            if files:
                latest = max(files, key=lambda p: p.stat().st_mtime)
            if latest:
                with open(latest, "r", encoding="utf-8") as f:
                    data = json.load(f)
                src = Path(str(data.get("image_meta", {}).get("source", ""))).name
                if src:
                    for cand_dir in (images_dir, raw_images_dir, self.base_dir):
                        candidate = cand_dir / src
                        if candidate.exists():
                            return candidate
        except Exception:
            pass
        try:
            m2 = re.search(r'(stage\d+_column_\d+)', prompt_file.name)
            if m2:
                fn2 = f"{m2.group(1)}.png"
                candidate3 = images_dir / fn2
                if candidate3.exists():
                    return candidate3
        except Exception:
            pass
        try:
            stem = prompt_file.stem.split("_")[0]
            for ext in [".png", ".jpg", ".jpeg", ".bmp"]:
                candidate = raw_images_dir / f"{stem}{ext}"
                if candidate.exists():
                    return candidate
        except Exception:
            pass
        return None
    def _extract_ocr_from_prompt(self, prompt_text: str) -> Optional[Dict]:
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
    def _get_result_dir(self, stage: str) -> Path:
        """获取结果目录"""
        if stage == 'stage_a':
            return self.results_a_dir
        elif stage == 'stage_b':
            return self.results_b_dir
        elif stage == 'stage_c':
            return self.results_c_dir
        else:
            raise ValueError(f"未知阶段: {stage}")
    
    def _generate_result_filename(self, prompt_file: Path, stage: str) -> str:
        """生成结果文件名"""
        # 从提示词文件名中提取基础名称
        base_name = prompt_file.stem
        
        # 移除_stage_x_prompt_时间戳部分
        if '_stage_' in base_name:
            base_name = base_name.split('_stage_')[0]
        
        # 生成新的时间戳
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # 生成结果文件名
        stage_letter = stage.split('_')[1]  # 'stage_a' -> 'a'
        result_filename = f"{base_name}_stage_{stage_letter}_result_{timestamp}.json"
        
        return result_filename
    
    def get_stats(self) -> Dict:
        """获取处理统计信息"""
        return self.state["stats"]
    
    def get_history(self, stage: Optional[str] = None, limit: int = 10) -> List[Dict]:
        """获取处理历史
        
        Args:
            stage: 阶段名称，None表示所有阶段
            limit: 返回的最大数量
        
        Returns:
            历史记录列表
        """
        history = []
        
        stages = [stage] if stage else ['stage_a', 'stage_b', 'stage_c']
        
        for s in stages:
            result_dir = self._get_result_dir(s)
            for file_path in result_dir.glob("*.json"):
                if file_path.name.startswith("error_"):
                    continue
                stat = file_path.stat()
                history.append({
                    'stage': s,
                    'file': file_path.name,
                    'size': stat.st_size,
                    'mtime': stat.st_mtime,
                    'time_str': datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
                })
        
        # 按时间排序
        history.sort(key=lambda x: x['mtime'], reverse=True)
        
        return history[:limit]
    
    def reset_processed_file(self, file_path: Path, stage: str):
        """重置文件的处理状态，允许重新处理"""
        file_str = str(file_path)
        if file_str in self.state["processed_files"][stage]:
            self.state["processed_files"][stage].remove(file_str)
            self._save_state()
    
    def check_api_config(self) -> Tuple[bool, str]:
        """检查API配置是否正确"""
        if not config:
            return False, "未找到config.py配置文件"
        
        if not hasattr(config, 'QWEN_API_KEY') or not config.QWEN_API_KEY:
            return False, "QWEN_API_KEY未配置"
        
        if not self.client:
            return False, "LLM客户端初始化失败"
        
        return True, "API配置正常"


if __name__ == "__main__":
    # 测试代码
    service = LLMService()
    
    print("="*60)
    print("大模型服务测试")
    print("="*60)
    
    # 检查配置
    ok, msg = service.check_api_config()
    print(f"\nAPI配置检查: {'✓' if ok else '✗'} {msg}")
    
    # 扫描待处理提示词
    print("\n扫描待处理提示词...")
    pending = service.scan_pending_prompts()
    print(f"  阶段A: {len(pending['stage_a'])} 个")
    print(f"  阶段B: {len(pending['stage_b'])} 个")
    print(f"  阶段C: {len(pending['stage_c'])} 个")
    
    # 显示统计信息
    print("\n处理统计:")
    stats = service.get_stats()
    for key, value in stats.items():
        print(f"  {key}: {value}")
    
    print("\n" + "="*60)

