#!/usr/bin/env python3
"""
规则系统：执行确定性的融合逻辑
实现Step 5的融合优先版算法：先融合成块，再用横线求块边界，最后串联成题块region
"""

import json
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from collections import defaultdict


class RuleSystem:
    """规则系统：融合优先版"""
    
    def __init__(self,
                 merged_data: Dict,
                 stage_b_result: Dict,
                 y_merge_gap: float = 3.0,
                 attach_gap: float = 5.0,
                 padding_up: float = 3.0,
                 max_gap_up: float = 15.0):
        """
        初始化规则系统
        
        Args:
            merged_data: 合并的OCR+横线数据
            stage_b_result: 阶段B语义判别结果
            y_merge_gap: 题号y重合判定阈值（归一化，默认3.0）
            attach_gap: 题号与group贴近判定阈值（归一化，默认5.0）
            padding_up: 题号上方安全间距（归一化，默认3.0）
            max_gap_up: 横线与题号最大允许距离（归一化，默认15.0）
        """
        self.merged_data = merged_data
        self.stage_b_result = stage_b_result
        
        # 配置参数
        self.y_merge_gap = y_merge_gap
        self.attach_gap = attach_gap
        self.padding_up = padding_up
        self.max_gap_up = max_gap_up
        
        # 数据容器
        self.ocr_items = []
        self.horizontal_lines = []
        self.semantic_annotations = {}
        self.image_meta = {}
        
        # 融合结果
        self.number_clusters = []  # 题号簇
        self.group_clusters = []   # semantic_group簇
        self.chunks = []            # 最终块
        
        self._load_data()
    
    def _load_data(self):
        """加载数据"""
        # 加载OCR items
        self.ocr_items = self.merged_data.get("ocr_items", [])
        self.horizontal_lines = self.merged_data.get("horizontal_lines", [])
        self.image_meta = self.merged_data.get("image_meta", {})
        
        # 加载语义标注，建立block_id到标注的映射
        annotations = self.stage_b_result.get("semantic_annotations", [])
        self.semantic_annotations = {
            ann["block_id"]: ann for ann in annotations
        }
        
        # 归一化OCR items的bbox到0-100
        h = self.image_meta.get("height", 1)
        w = self.image_meta.get("width", 1)
        
        for item in self.ocr_items:
            bbox = item.get("bbox", [0, 0, 0, 0])
            if len(bbox) == 4:
                item["bbox_norm"] = {
                    "x_left": (bbox[0] / w) * 100,
                    "y_top": (bbox[1] / h) * 100,
                    "x_right": (bbox[2] / w) * 100,
                    "y_bottom": (bbox[3] / h) * 100
                }
                item["center_y"] = (item["bbox_norm"]["y_top"] + item["bbox_norm"]["y_bottom"]) / 2
                item["center_x"] = (item["bbox_norm"]["x_left"] + item["bbox_norm"]["x_right"]) / 2
    
    def prepare_atoms(self):
        """8.2 数据准备：准备题号锚点和semantic_group簇"""
        # A) 题号锚点
        anchors = []
        for item in self.ocr_items:
            block_id = item.get("block_id")
            ann = self.semantic_annotations.get(block_id, {})
            
            if ann.get("is_question_number_candidate", False):
                bbox_norm = item.get("bbox_norm", {})
                anchors.append({
                    "anchor_id": f"a{block_id}",
                    "block_id": block_id,
                    "text": item.get("text", ""),
                    "y_top": bbox_norm.get("y_top", 0),
                    "y_bottom": bbox_norm.get("y_bottom", 0),
                    "center_y": item.get("center_y", 0),
                    "center_x": item.get("center_x", 0)
                })
        
        # B) semantic_group原子簇
        group_map = defaultdict(list)
        for item in self.ocr_items:
            block_id = item.get("block_id")
            ann = self.semantic_annotations.get(block_id, {})
            group_id = ann.get("semantic_group_id")
            
            if group_id:
                group_map[group_id].append(item)
        
        groups = []
        for group_id, blocks in group_map.items():
            # 取所有block的union
            y_tops = [b["bbox_norm"]["y_top"] for b in blocks]
            y_bottoms = [b["bbox_norm"]["y_bottom"] for b in blocks]
            
            # 获取group_type
            first_block_id = blocks[0].get("block_id")
            group_type = self.semantic_annotations.get(first_block_id, {}).get("semantic_group_type", "unknown")
            
            groups.append({
                "group_id": group_id,
                "group_type": group_type,
                "y_top": min(y_tops),
                "y_bottom": max(y_bottoms),
                "block_ids": [b.get("block_id") for b in blocks]
            })
        
        return anchors, groups
    
    def merge_question_number_anchors(self, anchors: List[Dict]) -> List[Dict]:
        """8.3 融合阶段①：题号融合（y重合放同簇）"""
        if not anchors:
            return []
        
        # 按center_y排序
        sorted_anchors = sorted(anchors, key=lambda a: a["center_y"])
        
        clusters = []
        current_cluster = [sorted_anchors[0]]
        
        for i in range(1, len(sorted_anchors)):
            anchor = sorted_anchors[i]
            prev_anchor = current_cluster[-1]
            
            # 判断y重合：区间有交叠或距离<y_merge_gap
            overlap = (min(anchor["y_bottom"], prev_anchor["y_bottom"]) - 
                      max(anchor["y_top"], prev_anchor["y_top"]))
            
            if overlap > 0 or abs(anchor["center_y"] - prev_anchor["center_y"]) < self.y_merge_gap:
                current_cluster.append(anchor)
            else:
                # 合并当前簇
                clusters.append(self._merge_anchor_cluster(current_cluster))
                current_cluster = [anchor]
        
        # 合并最后一个簇
        if current_cluster:
            clusters.append(self._merge_anchor_cluster(current_cluster))
        
        return clusters
    
    def _merge_anchor_cluster(self, cluster: List[Dict]) -> Dict:
        """合并题号簇"""
        y_tops = [a["y_top"] for a in cluster]
        y_bottoms = [a["y_bottom"] for a in cluster]
        anchor_ids = [a["anchor_id"] for a in cluster]
        
        # 提取题号（如果有多个，取第一个）
        question_ids = []
        for a in cluster:
            text = a.get("text", "")
            # 简单提取数字（实际可以更复杂）
            import re
            matches = re.findall(r'\d+', text)
            if matches:
                question_ids.append(matches[0])
        
        return {
            "cluster_id": f"nc{len(self.number_clusters) + 1}",
            "qnum_y_top": min(y_tops),
            "qnum_y_bottom": max(y_bottoms),
            "anchor_ids": anchor_ids,
            "question_ids": question_ids if question_ids else ["unknown"]
        }
    
    def link_clusters_into_chunks(self, number_clusters: List[Dict], group_clusters: List[Dict]) -> List[Dict]:
        """8.5 融合阶段③：题号簇↔组簇联通融合（形成最终块）"""
        # 创建图：节点=number_cluster+group_cluster
        nodes = []
        for nc in number_clusters:
            nodes.append({"type": "number", "data": nc, "id": nc["cluster_id"]})
        for gc in group_clusters:
            nodes.append({"type": "group", "data": gc, "id": gc["group_id"]})
        
        # 建立边：满足关联条件则连边
        edges = []
        for nc in number_clusters:
            for gc in group_clusters:
                if self._is_linked(nc, gc):
                    edges.append((nc["cluster_id"], gc["group_id"]))
        
        # 找联通分量
        components = self._find_connected_components(nodes, edges)
        
        # 每个联通分量=一个chunk
        chunks = []
        for idx, component in enumerate(components):
            chunk = {
                "chunk_id": f"c{idx + 1}",
                "number_clusters": [],
                "group_clusters": [],
                "question_ids": [],
                "semantic_groups": []
            }
            
            for node_id in component:
                # 找到对应的node
                for node in nodes:
                    if node["id"] == node_id:
                        if node["type"] == "number":
                            chunk["number_clusters"].append(node["data"])
                            chunk["question_ids"].extend(node["data"]["question_ids"])
                        else:
                            chunk["group_clusters"].append(node["data"])
                            chunk["semantic_groups"].append(node["data"]["group_id"])
                        break
            
            chunks.append(chunk)
        
        return chunks
    
    def _is_linked(self, number_cluster: Dict, group_cluster: Dict) -> bool:
        """判断题号簇与组簇是否应该关联"""
        nc_y_top = number_cluster["qnum_y_top"]
        nc_y_bottom = number_cluster["qnum_y_bottom"]
        gc_y_top = group_cluster["y_top"]
        gc_y_bottom = group_cluster["y_bottom"]
        
        # 条件1：y区间相交
        overlap = (min(nc_y_bottom, gc_y_bottom) - max(nc_y_top, gc_y_top))
        if overlap > 0:
            return True
        
        # 条件2：贴近（group在题号下方，且距离<=attach_gap）
        if 0 <= gc_y_top - nc_y_bottom <= self.attach_gap:
            return True
        
        return False
    
    def _find_connected_components(self, nodes: List[Dict], edges: List[Tuple]) -> List[List[str]]:
        """找联通分量（Union-Find算法）"""
        # 初始化
        parent = {node["id"]: node["id"] for node in nodes}
        
        def find(x):
            if parent[x] != x:
                parent[x] = find(parent[x])
            return parent[x]
        
        def union(x, y):
            px, py = find(x), find(y)
            if px != py:
                parent[px] = py
        
        # 合并边
        for u, v in edges:
            union(u, v)
        
        # 收集联通分量
        components_map = defaultdict(list)
        for node in nodes:
            root = find(node["id"])
            components_map[root].append(node["id"])
        
        return list(components_map.values())
    
    def calculate_chunk_boundaries(self, chunks: List[Dict]) -> List[Dict]:
        """8.6-8.7 块边界计算：用横线求上边界，串联求下边界"""
        # 按chunk的题号上界y坐标排序
        sorted_chunks = sorted(chunks, key=lambda c: self._get_chunk_qnum_y_top(c))
        
        for idx, chunk in enumerate(sorted_chunks):
            # 计算chunk内部边界
            chunk_qnum_y_top = self._get_chunk_qnum_y_top(chunk)
            chunk_qnum_y_bottom = self._get_chunk_qnum_y_bottom(chunk)
            chunk_content_y_top = self._get_chunk_content_y_top(chunk)
            chunk_content_y_bottom = self._get_chunk_content_y_bottom(chunk)
            
            chunk["chunk_qnum_y_top"] = chunk_qnum_y_top
            chunk["chunk_qnum_y_bottom"] = chunk_qnum_y_bottom
            chunk["chunk_content_y_top"] = chunk_content_y_top
            chunk["chunk_content_y_bottom"] = chunk_content_y_bottom
            
            # 用横线求上边界
            ref = chunk_qnum_y_top
            
            # 找题号上方最近的横线
            line_above = None
            for line in self.horizontal_lines:
                line_y = line.get("y_norm_0_100", 0)
                if line_y < ref:
                    if line_above is None or line_y > line_above:
                        # 检查距离是否在max_gap_up内
                        if ref - line_y <= self.max_gap_up:
                            line_above = line_y
            
            # 上一个chunk的下边界
            prev_chunk_bottom = 0.0 if idx == 0 else sorted_chunks[idx - 1].get("chunk_y_bottom", 0)
            
            # 三件套取最大值
            candidates = [prev_chunk_bottom, ref - self.padding_up]
            if line_above is not None:
                candidates.append(line_above)
            
            chunk["chunk_y_top"] = max(candidates)
        
        # 串联求下边界
        for idx in range(len(sorted_chunks) - 1):
            sorted_chunks[idx]["chunk_y_bottom"] = sorted_chunks[idx + 1]["chunk_y_top"]
        
        # 最后一块
        if sorted_chunks:
            sorted_chunks[-1]["chunk_y_bottom"] = 100.0
        
        return sorted_chunks
    
    def _get_chunk_qnum_y_top(self, chunk: Dict) -> float:
        """获取chunk的题号上界"""
        number_clusters = chunk.get("number_clusters", [])
        if number_clusters:
            return min(nc["qnum_y_top"] for nc in number_clusters)
        # 如果没有题号，用内容上界
        return self._get_chunk_content_y_top(chunk)
    
    def _get_chunk_qnum_y_bottom(self, chunk: Dict) -> float:
        """获取chunk的题号下界"""
        number_clusters = chunk.get("number_clusters", [])
        if number_clusters:
            return max(nc["qnum_y_bottom"] for nc in number_clusters)
        return self._get_chunk_content_y_bottom(chunk)
    
    def _get_chunk_content_y_top(self, chunk: Dict) -> float:
        """获取chunk的内容上界"""
        group_clusters = chunk.get("group_clusters", [])
        if group_clusters:
            return min(gc["y_top"] for gc in group_clusters)
        # 如果没有group，用题号上界
        number_clusters = chunk.get("number_clusters", [])
        if number_clusters:
            return min(nc["qnum_y_top"] for nc in number_clusters)
        return 0.0
    
    def _get_chunk_content_y_bottom(self, chunk: Dict) -> float:
        """获取chunk的内容下界"""
        group_clusters = chunk.get("group_clusters", [])
        if group_clusters:
            return max(gc["y_bottom"] for gc in group_clusters)
        # 如果没有group，用题号下界
        number_clusters = chunk.get("number_clusters", [])
        if number_clusters:
            return max(nc["qnum_y_bottom"] for nc in number_clusters)
        return 0.0
    
    def export_chunks(self) -> Dict:
        """8.9 输出chunk列表供阶段C审查"""
        # 为每个chunk生成文本摘要
        for chunk in self.chunks:
            text_parts = []
            for nc in chunk.get("number_clusters", []):
                for anchor_id in nc.get("anchor_ids", []):
                    # 找对应的block
                    block_id = int(anchor_id[1:]) if anchor_id.startswith("a") else None
                    if block_id:
                        for item in self.ocr_items:
                            if item.get("block_id") == block_id:
                                text_parts.append(item.get("text", ""))
                                break
            
            for gc in chunk.get("group_clusters", []):
                for block_id in gc.get("block_ids", []):
                    for item in self.ocr_items:
                        if item.get("block_id") == block_id:
                            text_parts.append(item.get("text", ""))
                            break
            
            chunk["text_summary"] = " ".join(text_parts[:10])  # 最多10个文本块
            
            # 添加region坐标
            chunk["region_norm_0_100"] = {
                "x_left": 0.0,  # 默认占满宽度
                "y_top": chunk.get("chunk_y_top", 0),
                "x_right": 100.0,
                "y_bottom": chunk.get("chunk_y_bottom", 100)
            }
        
        return {
            "image_meta": self.image_meta,
            "chunks": self.chunks,
            "summary": {
                "total_chunks": len(self.chunks),
                "total_question_numbers": sum(len(c.get("question_ids", [])) for c in self.chunks),
                "processing_params": {
                    "y_merge_gap": self.y_merge_gap,
                    "attach_gap": self.attach_gap,
                    "padding_up": self.padding_up,
                    "max_gap_up": self.max_gap_up
                }
            }
        }
    
    def run(self) -> Dict:
        """执行完整的规则融合流程"""
        # 8.2 准备原子对象
        anchors, groups = self.prepare_atoms()
        
        # 8.3 题号融合
        self.number_clusters = self.merge_question_number_anchors(anchors)
        
        # 8.4 group_cluster已天然不可拆
        self.group_clusters = groups
        
        # 8.5 联通融合
        self.chunks = self.link_clusters_into_chunks(self.number_clusters, self.group_clusters)
        
        # 8.6-8.7 块边界计算
        self.chunks = self.calculate_chunk_boundaries(self.chunks)
        
        # 8.9 输出
        return self.export_chunks()


def main():
    """测试函数"""
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python qiegecore_rule_system.py <merged_data.json> <stage_b_result.json>")
        sys.exit(1)
    
    merged_path = sys.argv[1]
    stage_b_path = sys.argv[2]
    
    try:
        with open(merged_path, 'r', encoding='utf-8') as f:
            merged_data = json.load(f)
        
        with open(stage_b_path, 'r', encoding='utf-8') as f:
            stage_b_result = json.load(f)
        
        # 运行规则系统
        rule_system = RuleSystem(merged_data, stage_b_result)
        result = rule_system.run()
        
        # 输出结果
        print(json.dumps(result, ensure_ascii=False, indent=2))
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

