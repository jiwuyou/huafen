#!/usr/bin/env python3
"""
终结器：应用阶段C修复建议，生成最终题卡模板
"""

import os
import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent))


class Finalizer:
    """终结器 - 应用修复建议生成最终模板"""
    
    # semantic_group_type到template的映射
    TEMPLATE_MAPPING = {
        "single_choice": {"choice_grid": {"options": 4}},
        "multiple_choice": {"choice_grid": {"options": 4, "multiple": True}},
        "blank_filling": {"blank_lines": 1},
        "short_answer": {"blank_lines": 3},
        "big_question": {"blank_lines": 5},
        "essay": {"blank_lines": 10},
        "non_answer_material": {"type": "material"}
    }
    
    def __init__(self):
        pass
    
    def apply_suggestions(self, chunks: List[Dict], suggestions: List[Dict]) -> List[Dict]:
        """
        应用阶段C的修复建议
        
        Args:
            chunks: 原始chunk列表
            suggestions: 修复建议列表
        
        Returns:
            修复后的chunk列表
        """
        # 创建chunk_id到chunk的映射
        chunk_map = {c["chunk_id"]: c for c in chunks}
        modified_chunks = chunks.copy()
        
        for suggestion in suggestions:
            action = suggestion.get("action")
            chunk_id = suggestion.get("chunk_id")
            
            if action == "merge_with_next":
                modified_chunks = self._merge_chunks(modified_chunks, chunk_id, "next")
            elif action == "merge_with_prev":
                modified_chunks = self._merge_chunks(modified_chunks, chunk_id, "prev")
            elif action == "assign_question_id":
                self._assign_question_id(modified_chunks, chunk_id, suggestion.get("suggested_question_id"))
            elif action == "split_at":
                # split功能较复杂，这里简化处理
                print(f"  提示: chunk {chunk_id} 需要分割，建议手动处理")
        
        return modified_chunks
    
    def _merge_chunks(self, chunks: List[Dict], chunk_id: str, direction: str) -> List[Dict]:
        """合并chunk"""
        # 找到目标chunk
        idx = -1
        for i, c in enumerate(chunks):
            if c["chunk_id"] == chunk_id:
                idx = i
                break
        
        if idx == -1:
            return chunks
        
        # 确定要合并的两个chunk
        if direction == "next" and idx < len(chunks) - 1:
            chunk1 = chunks[idx]
            chunk2 = chunks[idx + 1]
            merge_idx = idx
        elif direction == "prev" and idx > 0:
            chunk1 = chunks[idx - 1]
            chunk2 = chunks[idx]
            merge_idx = idx - 1
        else:
            return chunks
        
        # 合并
        merged = {
            "chunk_id": chunk1["chunk_id"],
            "question_ids": list(set(chunk1.get("question_ids", []) + chunk2.get("question_ids", []))),
            "semantic_groups": chunk1.get("semantic_groups", []) + chunk2.get("semantic_groups", []),
            "number_clusters": chunk1.get("number_clusters", []) + chunk2.get("number_clusters", []),
            "group_clusters": chunk1.get("group_clusters", []) + chunk2.get("group_clusters", []),
            "chunk_y_top": min(chunk1.get("chunk_y_top", 0), chunk2.get("chunk_y_top", 0)),
            "chunk_y_bottom": max(chunk1.get("chunk_y_bottom", 100), chunk2.get("chunk_y_bottom", 100)),
            "region_norm_0_100": {
                "x_left": 0.0,
                "y_top": min(chunk1.get("chunk_y_top", 0), chunk2.get("chunk_y_top", 0)),
                "x_right": 100.0,
                "y_bottom": max(chunk1.get("chunk_y_bottom", 100), chunk2.get("chunk_y_bottom", 100))
            }
        }
        
        # 删除被合并的两个chunk，插入新chunk
        new_chunks = chunks[:merge_idx] + [merged] + chunks[merge_idx + 2:]
        return new_chunks
    
    def _assign_question_id(self, chunks: List[Dict], chunk_id: str, question_id: str):
        """为chunk指定题号"""
        for chunk in chunks:
            if chunk["chunk_id"] == chunk_id:
                if question_id not in chunk.get("question_ids", []):
                    chunk.setdefault("question_ids", []).append(question_id)
                break
    
    def generate_final_template(self, chunks_data: Dict, stage_c_result: Optional[Dict] = None) -> Dict:
        """
        生成最终题卡模板
        
        Args:
            chunks_data: 规则系统输出的chunk数据
            stage_c_result: 阶段C修复建议（可选）
        
        Returns:
            最终题卡模板JSON
        """
        chunks = chunks_data.get("chunks", [])
        
        # 如果有阶段C建议，应用修复
        if stage_c_result:
            suggestions = stage_c_result.get("suggestions", [])
            if suggestions:
                print(f"  应用 {len(suggestions)} 个修复建议...")
                chunks = self.apply_suggestions(chunks, suggestions)
        
        # 生成最终模板
        template_chunks = []
        for chunk in chunks:
            # 确定semantic_group_type
            group_clusters = chunk.get("group_clusters", [])
            if group_clusters:
                group_type = group_clusters[0].get("group_type", "unknown")
            else:
                group_type = "unknown"
            
            # 映射到template
            template = self.TEMPLATE_MAPPING.get(group_type, {"blank_lines": 1})
            
            # 构建chunk输出
            template_chunk = {
                "chunk_id": chunk["chunk_id"],
                "question_ids": chunk.get("question_ids", []),
                "semantic_groups": [
                    {
                        "semantic_group_id": gc.get("group_id"),
                        "semantic_group_type": gc.get("group_type")
                    } for gc in group_clusters
                ],
                "region_norm_0_100": chunk.get("region_norm_0_100", {}),
                "template": template
            }
            
            template_chunks.append(template_chunk)
        
        # 组装最终输出
        image_meta = chunks_data.get("image_meta", {})
        result = {
            "paper_id": image_meta.get("source", "unknown").replace(".jpg", "").replace(".png", ""),
            "pages": [
                {
                    "page_id": 1,
                    "chunks": template_chunks
                }
            ],
            "generation_info": {
                "timestamp": datetime.now().isoformat(),
                "total_chunks": len(template_chunks),
                "total_questions": sum(len(c["question_ids"]) for c in template_chunks)
            }
        }
        
        return result
    
    def process(self, chunks_file: Path, stage_c_file: Optional[Path] = None, output_file: Optional[Path] = None) -> bool:
        """
        处理单个文件
        
        Args:
            chunks_file: 规则系统输出文件
            stage_c_file: 阶段C结果文件（可选）
            output_file: 输出文件路径（可选）
        
        Returns:
            是否成功
        """
        try:
            print(f"\n生成最终模板...")
            print(f"  输入: {chunks_file.name}")
            
            # 加载chunks数据
            with open(chunks_file, 'r', encoding='utf-8') as f:
                chunks_data = json.load(f)
            
            # 加载阶段C结果（如果有）
            stage_c_result = None
            if stage_c_file and stage_c_file.exists():
                print(f"  阶段C建议: {stage_c_file.name}")
                with open(stage_c_file, 'r', encoding='utf-8') as f:
                    stage_c_result = json.load(f)
            
            # 生成最终模板
            final_template = self.generate_final_template(chunks_data, stage_c_result)
            
            # 确定输出路径
            if not output_file:
                output_dir = Path("qiegecore/10_final_templates")
                output_dir.mkdir(parents=True, exist_ok=True)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                base_name = chunks_file.stem.replace("_chunks", "")
                output_file = output_dir / f"{base_name}_template_{timestamp}.json"
            
            # 保存
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(final_template, f, ensure_ascii=False, indent=2)
            
            print(f"  ✓ 最终模板已生成: {output_file.name}")
            print(f"  ✓ 包含 {len(final_template['pages'][0]['chunks'])} 个题块")
            return True
            
        except Exception as e:
            print(f"  [ERROR] 生成失败: {e}")
            import traceback
            traceback.print_exc()
            return False


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(description="终结器 - 生成最终题卡模板")
    parser.add_argument("chunks_file", help="规则系统输出的chunks文件")
    parser.add_argument("--stage-c", help="阶段C修复建议文件（可选）")
    parser.add_argument("--output", help="输出文件路径（可选）")
    
    args = parser.parse_args()
    
    chunks_file = Path(args.chunks_file)
    stage_c_file = Path(args.stage_c) if args.stage_c else None
    output_file = Path(args.output) if args.output else None
    
    finalizer = Finalizer()
    success = finalizer.process(chunks_file, stage_c_file, output_file)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

