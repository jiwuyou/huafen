# API 文档

## AnswerSheetSplitter 类

### 初始化

```python
from answer_sheet_splitter import AnswerSheetSplitter

splitter = AnswerSheetSplitter(
    api_key: str,           # Qwen API Key（必填，支持 .env 自动加载）
    expected_columns: int | None = None,   # 预期栏数（默认自动判断）
    base_url: str | None = None,           # OpenAI 兼容接口 Base URL（可选）
    model: str | None = None               # 模型名称（可选）
)
```

**参数说明**：
- `api_key`：Qwen API Key（支持从 `.env` 或环境变量读取 `QWEN_API_KEY`）
- `expected_columns`：预期的答题卡栏数
  - 若为 `None`：由模型自动判断栏数
  - 指定 `2/3` 时将作为参考传入提示词
- `base_url`：OpenAI 兼容接口地址，推荐 `https://dashscope.aliyuncs.com/compatible-mode/v1`
- `model`：模型名称，例如 `qwen3-235b-a22b`

**示例**：
```python
# 处理答题卡（自动判断栏数）
splitter = AnswerSheetSplitter(
    api_key="your-qwen-api-key",
    expected_columns=None,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

# 可选：指定模型
splitter_specific = AnswerSheetSplitter(
    api_key="your-qwen-api-key",
    expected_columns=None,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1",
    model="qwen3-235b-a22b"
)
```

---

### 主方法

#### `process(image_path, output_dir)`

完整处理流程（阶段 0-3）。

```python
result = splitter.process(
    image_path: str,          # 输入图片路径
    output_dir: str = "./output"  # 输出目录（默认 ./output）
)
```

**参数**：
- `image_path`：输入图片的文件路径（支持 PNG、JPG、JPEG）
- `output_dir`：输出目录，会自动创建（包含中间结果 + 裁剪图像）

**返回值**：
```python
{
    "preprocessed": {  # 阶段 0 结果
        "image_meta": {"width": 2160, "height": 3000},
        "ocr_items": [...],
        "vertical_lines": [...]
    },
    "question_numbers": {  # 阶段 1 结果
        "question_numbers": [...],
        "removed_items": [...],
        "summary": {...}
    },
    "columns": {  # 阶段 2 结果
        "columns": [
            {"index": 0, "x_left": 0, "x_right": 720},
            ...
        ]
    },
    "cropped_files": [  # 阶段 3 结果
        "./output/column_0.png",
        "./output/column_1.png"
    ]
}
```

**示例**：
```python
result = splitter.process(
    "exam_sheet.png",
    "./my_output"
)

print(f"检测到 {len(result['columns']['columns'])} 个栏")
for file in result['cropped_files']:
    print(f"已保存：{file}")
```

---

### 分阶段方法

如果需要单独执行某个阶段，可以调用以下方法：

#### `stage0_preprocess(image_path)`

阶段 0：预处理（OCR + 竖线检测）。

```python
preprocessed = splitter.stage0_preprocess(
    image_path: str  # 输入图片路径
)
```

**返回值**：
```python
{
    "image_meta": {
        "width": 2160,
        "height": 3000,
        "path": "exam_sheet.png"
    },
    "ocr_items": [
        {
            "text": "1.",
            "box": [[100, 200], [130, 200], [130, 230], [100, 230]],
            "cx": 115.0,
            "cy": 215.0,
            "confidence": 0.98
        },
        ...
    ],
    "vertical_lines": [
        {
            "x": 720.5,
            "y1": 50.0,
            "y2": 2950.0,
            "length": 2900.0,
            "length_ratio": 0.967
        },
        ...
    ]
}
```

**示例**：
```python
data = splitter.stage0_preprocess("exam_sheet.png")
print(f"识别到 {len(data['ocr_items'])} 个文本")
print(f"检测到 {len(data['vertical_lines'])} 条竖线")
```

#### `stage1_clean_questions(image_path, preprocessed_data)`

阶段 1：清洗题号（调用 Qwen / OpenAI 兼容接口）。

```python
question_numbers = splitter.stage1_clean_questions(
    image_path: str,          # 图片路径
    preprocessed_data: Dict   # 阶段 0 的输出
)
```

**返回值**：
```python
{
    "question_numbers": [
        {
            "num": 1,
            "raw_text": "1.",
            "cx": 100.0,
            "cy": 200.0,
            "box": [[...], ...],
            "column_index": 0,
            "item_type": "question_number",
            "reasoning": "第一栏第一题，位置正常"
        },
        ...
    ],
    "removed_items": [
        {
            "raw_text": "第1题",
            "cx": 500.0,
            "cy": 205.0,
            "reason": "居中标题，与左侧 '1.' 重复"
        },
        ...
    ],
    "summary": {
        "total_found": 45,
        "total_removed": 12,
        "final_count": 33,
        "columns_detected": 2
    }
}
```

**示例**：
```python
preprocessed = splitter.stage0_preprocess("exam_sheet.png")
questions = splitter.stage1_clean_questions("exam_sheet.png", preprocessed)

print(f"保留 {len(questions['question_numbers'])} 个题号")
print(f"删除 {len(questions['removed_items'])} 个重复项")
```

#### `stage2_calculate_boundaries(image_path, preprocessed_data, question_numbers)`

阶段 2：计算栏边界（调用 Qwen / OpenAI 兼容接口）。

```python
columns = splitter.stage2_calculate_boundaries(
    image_path: str,          # 图片路径
    preprocessed_data: Dict,  # 阶段 0 的输出
    question_numbers: Dict    # 阶段 1 的输出
)
```

**返回值**：
```python
{
    "columns": [
        {
            "index": 0,
            "x_left": 0,
            "x_right": 720,
            "source_type": "estimated",
            "reasoning": "第一栏，左边界为 0"
        },
        {
            "index": 1,
            "x_left": 721,
            "x_right": 1440,
            "source_type": "double_line",
            "reference_lines": [715, 725],
            "reasoning": "找到双竖线，取中点"
        }
    ],
    "summary": {
        "total_columns": 2,
        "image_width": 2160,
        "average_column_width": 1080
    }
}
```

**示例**：
```python
preprocessed = splitter.stage0_preprocess("exam_sheet.png")
questions = splitter.stage1_clean_questions("exam_sheet.png", preprocessed)
columns = splitter.stage2_calculate_boundaries("exam_sheet.png", preprocessed, questions)

for col in columns['columns']:
    print(f"栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")
```

#### `stage3_crop_columns(image_path, columns, output_dir)`

阶段 3：裁剪图像。

```python
cropped_files = splitter.stage3_crop_columns(
    image_path: str,    # 图片路径
    columns: Dict,      # 阶段 2 的输出
    output_dir: str     # 输出目录
)
```

**返回值**：
```python
[
    "./output/column_0.png",
    "./output/column_1.png",
    "./output/column_2.png"
]
```

**示例**：
```python
# ... 执行阶段 0-2 ...
files = splitter.stage3_crop_columns("exam_sheet.png", columns, "./output")
print(f"已保存 {len(files)} 个栏图像")
```

---

## 数据结构详解

### OCR Item

```python
{
    "text": str,           # 识别的文本
    "box": List[List[float]],  # 边界框 [[x1,y1], [x2,y2], [x3,y3], [x4,y4]]
    "cx": float,           # 中心点 x 坐标
    "cy": float,           # 中心点 y 坐标
    "confidence": float    # 置信度（0-1）
}
```

### Vertical Line

```python
{
    "x": float,           # x 坐标
    "y1": float,          # 起点 y 坐标
    "y2": float,          # 终点 y 坐标
    "length": float,      # 长度（像素）
    "length_ratio": float # 长度比例（相对于图像高度）
}
```

### Question Number

```python
{
    "num": int | str,     # 题号（数字或字母）
    "raw_text": str,      # 原始文本（如 "1." 或 "A."）
    "cx": float,          # 中心点 x 坐标
    "cy": float,          # 中心点 y 坐标
    "box": List[List[float]],  # 边界框
    "column_index": int,  # 所属栏索引
    "item_type": str,     # 类型："question_number" | "choice_option" | "sub_question"
    "reasoning": str      # 保留理由
}
```

### Column

```python
{
    "index": int,         # 栏索引（从 0 开始）
    "x_left": int,        # 左边界 x 坐标
    "x_right": int,       # 右边界 x 坐标
    "source_type": str,   # 来源类型："double_line" | "single_line" | "estimated"
    "reference_lines": List[float] | None,  # 参考竖线的 x 坐标
    "reasoning": str      # 计算逻辑说明
}
```

---

## 错误处理

### FileNotFoundError
```python
try:
    result = splitter.process("non_existent.png")
except FileNotFoundError as e:
    print(f"文件不存在：{e}")
```

### ValueError
```python
try:
    result = splitter.process("corrupted.png")
except ValueError as e:
    print(f"图片格式错误：{e}")
```

### OpenAI 兼容 API 错误
```python
try:
    result = splitter.process("exam_sheet.png")
except Exception as e:
    print(f"API 调用失败：{e}")
    # 可能原因：
    # 1. API Key 无效
    # 2. 网络问题
    # 3. 配额用尽
```

---

## 最佳实践

### 1. 批量处理时复用阶段 0

```python
# ❌ 不推荐（重复 OCR）
for image in images:
    result = splitter.process(image)

# ✅ 推荐（复用预处理结果）
preprocessed_cache = {}
for image in images:
    if image not in preprocessed_cache:
        preprocessed_cache[image] = splitter.stage0_preprocess(image)
    
    preprocessed = preprocessed_cache[image]
    questions = splitter.stage1_clean_questions(image, preprocessed)
    columns = splitter.stage2_calculate_boundaries(image, preprocessed, questions)
    files = splitter.stage3_crop_columns(image, columns, f"./output/{image}")
```

### 2. 保存中间结果

```python
import json

# 阶段 0
preprocessed = splitter.stage0_preprocess("exam.png")
with open("stage0.json", "w") as f:
    json.dump(preprocessed, f, indent=2)

# 阶段 1
questions = splitter.stage1_clean_questions("exam.png", preprocessed)
with open("stage1.json", "w") as f:
    json.dump(questions, f, indent=2)

# 阶段 2
columns = splitter.stage2_calculate_boundaries("exam.png", preprocessed, questions)
with open("stage2.json", "w") as f:
    json.dump(columns, f, indent=2)
```

### 3. 调试时检查中间结果

```python
# 查看被删除的题号
questions = splitter.stage1_clean_questions("exam.png", preprocessed)
print("被删除的项目：")
for item in questions["removed_items"]:
    print(f"  '{item['raw_text']}' at ({item['cx']}, {item['cy']})")
    print(f"    原因：{item['reason']}")

# 查看栏分割依据
columns = splitter.stage2_calculate_boundaries("exam.png", preprocessed, questions)
for col in columns["columns"]:
    print(f"\n栏 {col['index']}: [{col['x_left']}, {col['x_right']}]")
    print(f"  来源：{col['source_type']}")
    print(f"  理由：{col['reasoning']}")
```

---

## 性能优化

### 使用 GPU 加速 OCR

```python
# 修改 answer_sheet_splitter.py 中的初始化
self.ocr = PaddleOCR(
    use_angle_cls=True,
    lang='ch',
    use_gpu=True,  # 启用 GPU
    show_log=False
)
```

### 调整图片分辨率

```python
import cv2

# 降低分辨率以加快处理（适用于高分辨率扫描件）
img = cv2.imread("exam_sheet.png")
h, w = img.shape[:2]
if h > 3000:
    scale = 3000 / h
    img = cv2.resize(img, None, fx=scale, fy=scale)
    cv2.imwrite("exam_sheet_resized.png", img)
    
result = splitter.process("exam_sheet_resized.png")
```

### 并行处理多张图片

```python
from concurrent.futures import ThreadPoolExecutor

def process_single(image_path):
    splitter = AnswerSheetSplitter(
        api_key=os.environ['QWEN_API_KEY'],
        expected_columns=None,
        base_url=os.environ.get('QWEN_API_BASE_URL')
    )
    return splitter.process(image_path, f"./output/{Path(image_path).stem}")

images = ["sheet_001.png", "sheet_002.png", "sheet_003.png"]

with ThreadPoolExecutor(max_workers=3) as executor:
    results = list(executor.map(process_single, images))
```

---

## 常见问题

### Q: 如何处理倾斜的答题卡？

A: 在阶段 0 之前先旋转图片：
```python
import cv2
import numpy as np

def rotate_image(image_path, angle):
    img = cv2.imread(image_path)
    h, w = img.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    rotated = cv2.warpAffine(img, M, (w, h), 
                             flags=cv2.INTER_CUBIC,
                             borderMode=cv2.BORDER_REPLICATE)
    cv2.imwrite("rotated.png", rotated)
    return "rotated.png"

# 旋转 2 度
rotated_path = rotate_image("exam_sheet.png", 2)
result = splitter.process(rotated_path)
```

### Q: 如何自定义阈值？

A: 修改 Prompt 或者直接在代码中调整：
```python
# 在 _get_stage1_prompt 中修改同行判断阈值
# 将 "±30px" 改为 "±40px"

# 在 _detect_vertical_lines 中修改长竖线阈值
minLineLength=h * 0.4  # 从 0.3 改为 0.4
```

### Q: API 调用失败怎么办？

A: 添加重试逻辑：
```python
import time

def process_with_retry(splitter, image_path, max_retries=3):
    for attempt in range(max_retries):
        try:
            return splitter.process(image_path)
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 指数退避
                print(f"API 调用失败，{wait_time}秒后重试...")
                time.sleep(wait_time)
            else:
                raise
```
