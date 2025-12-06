#!/usr/bin/env python3
"""
答题卡栏分割系统 - 主程序
三阶段流程：
  阶段 0: PaddleOCR + OpenCV 预处理
  阶段 1: Qwen（OpenAI 兼容）清洗题号
  阶段 2: Qwen（OpenAI 兼容）计算栏边界
  阶段 3: OpenCV 裁剪图像
"""

import os
import json
import base64
import cv2
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple
from paddleocr import PaddleOCR
from openai import OpenAI


# 规避 Windows 下 oneDNN/MKL/OpenMP 冲突导致的随机崩溃
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("CUDA_VISIBLE_DEVICES", "")  # 强制使用 CPU
os.environ.setdefault("FLAGS_use_mkldnn", "0")     # 关闭 MKL-DNN，避免部分机器崩溃

class AnswerSheetSplitter:
    """答题卡栏分割器"""

    def __init__(self, api_key: str, expected_columns: int = None, base_url: str = None, model: str = None):
        """
        初始化

        Args:
            api_key: Qwen (OpenAI 兼容) API key
            expected_columns: 预期栏数（可选；若不提供由模型自动判断）
            base_url: OpenAI 兼容接口的 Base URL（千问：https://dashscope.aliyuncs.com/compatible-mode/v1）
            model: LLM 模型名称（如 qwen3-235b-a22b 或视觉模型）
        """
        self.api_key = api_key
        self.expected_columns = expected_columns
        # 与工作正常的脚本保持一致的初始化参数
        self.ocr = PaddleOCR(
            lang='ch',
            use_doc_orientation_classify=False,
            use_doc_unwarping=False,
            use_textline_orientation=False,
        )
        # 初始化 OpenAI 兼容客户端（Qwen）
        self.client = OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key)
        # 默认模型名称，可通过参数或环境变量覆盖
        self.model = model or os.environ.get('MODEL') or 'qwen3-235b-a22b'
        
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
        
        print("=" * 60)
        print("开始处理答题卡：", image_path)
        print("=" * 60)
        
        # 阶段 0: 预处理
        print("\n[阶段 0] 预处理 (PaddleOCR + OpenCV)...")
        preprocessed_data = self.stage0_preprocess(image_path)
        
        # 保存预处理结果（确保纯 Python 原生类型）
        with open(output_path / "stage0_preprocessed.json", "w", encoding="utf-8") as f:
            json.dump(self._to_native(preprocessed_data), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 识别到 {len(preprocessed_data['ocr_items'])} 个文本")
        print(f"  ✓ 检测到 {len(preprocessed_data['vertical_lines'])} 条竖线")
        
        # 阶段 1: 清洗题号
        print("\n[阶段 1] 清洗题号 (Qwen/兼容 OpenAI)...")
        question_numbers = self.stage1_clean_questions(image_path, preprocessed_data)
        
        # 保存题号清洗结果
        with open(output_path / "stage1_questions.json", "w", encoding="utf-8") as f:
            json.dump(self._to_native(question_numbers), f, ensure_ascii=False, indent=2)
        print(f"  ✓ 保留 {len(question_numbers['question_numbers'])} 个题号")
        print(f"  ✓ 删除 {len(question_numbers.get('removed_items', []))} 个重复项")
        
        # 阶段 2: 计算栏边界
        print("\n[阶段 2] 计算栏边界 (Qwen/兼容 OpenAI)...")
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
        
        # 阶段 3: 裁剪图像
        print("\n[阶段 3] 裁剪图像 (OpenCV)...")
        crop_results = self.stage3_crop_columns(image_path, columns, output_dir)
        print(f"  ✓ 已保存 {len(crop_results)} 个栏图像")
        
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

        # 2. OCR 识别（严格参考 detect_and_visualize_all_text.py 的实现）
        ocr_items: List[Dict] = []
        try:
            results = self.ocr.predict(img)
            if not results:
                print("  ⚠️ OCR 没有识别到任何文本。")
            else:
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
                    # 若进行了缩放，映射回原始尺寸
                    if scale_factor != 1.0:
                        box_arr = box_arr / scale_factor
                    # 计算中心点（与现有 Stage 1 prompt 对齐）
                    cx = float(np.mean(box_arr[:, 0]))
                    cy = float(np.mean(box_arr[:, 1]))
                    ocr_items.append({
                        "text": raw_text,
                        "box": box_arr.tolist(),
                        "cx": float(round(cx, 2)),
                        "cy": float(round(cy, 2)),
                        "confidence": float(score) if score is not None else 0.0,
                    })
                # 排序：先按 y 再按 x（参考 demo 的输出顺序）
                ocr_items.sort(key=lambda d: (d["cy"], d["cx"]))
        except Exception as e:
            print(f"  ⚠️ OCR 识别失败，跳过并继续：{e}")
        
        # 3. 检测竖线（在原始尺寸图像上进行，坐标一致）
        vertical_lines = self._detect_vertical_lines(orig_img)
        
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
    """主函数示例"""
    import argparse
    from pathlib import Path

    # 尝试加载 .env 配置（如果存在）
    def load_env():
        candidates = [
            Path(__file__).resolve().parent / ".env",
            Path.cwd() / ".env",
        ]
        for env_path in candidates:
            if env_path.exists():
                try:
                    for line in env_path.read_text(encoding="utf-8").splitlines():
                        line = line.strip()
                        if not line or line.startswith("#"):
                            continue
                        if "=" in line:
                            # 去除内联注释
                            if "#" in line:
                                line = line.split("#", 1)[0].strip()
                            key, val = line.split("=", 1)
                            key = key.strip()
                            val = val.strip().strip('"').strip("'")
                            if key and val and not os.environ.get(key):
                                os.environ[key] = val
                    # 兼容 MODEL/MODEL_NAME
                    if os.environ.get('MODEL_NAME') and not os.environ.get('MODEL'):
                        os.environ['MODEL'] = os.environ['MODEL_NAME']
                except Exception:
                    pass

    load_env()
    
    parser = argparse.ArgumentParser(description="答题卡栏分割系统")
    parser.add_argument("image", help="输入图片路径")
    parser.add_argument("--api-key", default=os.environ.get('QWEN_API_KEY'), help="Qwen API Key（默认取环境变量 QWEN_API_KEY）")
    # 不再预设列数，交由模型判断
    parser.add_argument("--output", default="./output", help="输出目录（默认 ./output）")
    parser.add_argument("--base-url", default=os.environ.get('QWEN_API_BASE_URL'), help="OpenAI 兼容 Base URL（默认取环境变量 QWEN_API_BASE_URL）")
    parser.add_argument("--model", default=os.environ.get('MODEL') or os.environ.get('MODEL_NAME') or 'qwen3-235b-a22b', help="模型名称（默认取环境变量 MODEL/MODEL_NAME 或 qwen3-235b-a22b）")
    
    args = parser.parse_args()

    if not args.api_key:
        raise SystemExit("错误：未提供 QWEN_API_KEY（请通过 --api-key 或设置环境变量 QWEN_API_KEY）")
    
    # 创建分割器
    splitter = AnswerSheetSplitter(
        api_key=args.api_key,
        expected_columns=None,
        base_url=args.base_url,
        model=args.model
    )
    
    # 处理
    result = splitter.process(args.image, args.output)
    
    print("\n处理结果：")
    print(f"  - 预处理数据: {args.output}/stage0_preprocessed.json")
    print(f"  - 题号清洗结果: {args.output}/stage1_questions.json")
    print(f"  - 栏边界数据: {args.output}/stage2_columns.json")
    print(f"  - 裁剪图像: {', '.join([Path(f).name for f in result['cropped_files']])}")


if __name__ == "__main__":
    main()
