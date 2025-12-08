#!/usr/bin/env python3
"""阶段 2 提示词构造"""

import json


def build_prompt(input_data: dict) -> str:
    data_json = json.dumps(input_data, ensure_ascii=False, indent=2)
    return """# 任务：计算答题卡栏边界并确定栏数

根据题号分布和竖线特征，计算每个大栏的精确分割线位置。

## 输入数据
```json
%s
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
}
```

**source_type 说明**：
- `"double_line"` - 使用双竖线的中点
- `"single_line"` - 使用单根竖线
- `"estimated"` - 估算值（无竖线）

请开始分析并输出 JSON 结果。""" % data_json