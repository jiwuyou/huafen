# 快速入门指南

10 分钟上手答题卡栏分割系统！

## 步骤 1: 环境准备（5 分钟）

### 1.1 克隆/下载代码

```bash
# 假设你已经有了这些文件
cd answer_sheet_splitter/
```

### 1.2 安装依赖

```bash
# 创建虚拟环境（推荐）
python3 -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖包
pip install -r requirements.txt
```

**注意**：首次运行 PaddleOCR 会自动下载模型（约 100MB），请耐心等待。

### 1.3 获取 Qwen API Key 与 Base URL

1. 前往阿里云百炼（DashScope）控制台
2. 创建并复制 Qwen API Key（例如：`sk-xxxx...`）
3. 使用 OpenAI 兼容接口 Base URL：`https://dashscope.aliyuncs.com/compatible-mode/v1`

### 1.4 设置环境变量（PowerShell 示例）

```bash
# Windows (PowerShell)
$env:QWEN_API_KEY="你的Qwen密钥"
$env:QWEN_API_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
# 可选：指定模型名称
$env:MODEL="qwen3-235b-a22b"
```

### 1.5 验证安装

```bash
python test_setup.py
```

如果所有测试通过，你就可以开始使用了！

---

## 步骤 2: 第一次运行（3 分钟）

### 2.1 准备答题卡图片

准备一张答题卡扫描件（PNG 或 JPG 格式），例如：`my_exam_sheet.png`

**推荐图片质量**：
- 分辨率：300 DPI
- 尺寸：2000×3000 像素或更高
- 格式：PNG（推荐）或 JPG
- 对比度：清晰可辨认文字

### 2.2 运行命令

```bash
python answer_sheet_splitter.py \
    my_exam_sheet.png \
    --output ./my_output
# 可选：覆盖环境变量提供的配置
# --api-key $env:QWEN_API_KEY --model $env:MODEL
```

**参数说明**：
- `my_exam_sheet.png`：你的答题卡图片路径
- `--output ./my_output`：输出目录
- 栏数由模型自动判断，代码已不再需要 `--columns` 参数。

### 2.3 查看结果

处理完成后，查看 `./my_output` 目录：

```
my_output/
├── stage0_preprocessed.json  # OCR 和竖线检测结果
├── stage1_questions.json     # 清洗后的题号
├── stage2_columns.json       # 栏边界坐标
├── column_0.png              # 第一栏图像
└── column_1.png              # 第二栏图像
```

打开 `column_0.png` 和 `column_1.png`，看看分割效果！

---

## 步骤 3: Python 代码使用（2 分钟）

### 3.1 创建脚本

新建 `my_script.py`：

```python
from answer_sheet_splitter import AnswerSheetSplitter
import os

# 初始化（使用 .env 或环境变量中的 Qwen 配置）
splitter = AnswerSheetSplitter(
    api_key=os.environ['QWEN_API_KEY'],
    expected_columns=None,  # 由模型自动判断栏数
    base_url=os.environ.get('QWEN_API_BASE_URL'),
    model=os.environ.get('MODEL') or 'qwen3-235b-a22b'
)

# 处理答题卡
result = splitter.process(
    image_path="my_exam_sheet.png",
    output_dir="./my_output"
)

# 打印结果
print(f"检测到 {len(result['columns']['columns'])} 个栏")
for col in result['columns']['columns']:
    print(f"  栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")

print(f"\n已保存 {len(result['cropped_files'])} 个裁剪图像：")
for file in result['cropped_files']:
    print(f"  {file}")
```

### 3.2 运行脚本

```bash
python my_script.py
```

---

## 常见场景示例

### 场景 1: 处理 3 栏答题卡

```bash
python answer_sheet_splitter.py \
    exam_3col.png \
    --output ./output_3col
# 栏数由模型自动判断，无需传入 --columns
```

### 场景 2: 批量处理多张答题卡

创建 `batch_process.py`：

```python
from answer_sheet_splitter import AnswerSheetSplitter
import os
from pathlib import Path

api_key = os.environ['QWEN_API_KEY']
splitter = AnswerSheetSplitter(
    api_key=api_key,
    expected_columns=None,
    base_url=os.environ.get('QWEN_API_BASE_URL')
)

# 获取所有 PNG 文件
image_dir = Path("./exam_sheets")
images = list(image_dir.glob("*.png"))

print(f"找到 {len(images)} 张答题卡，开始处理...\n")

for i, image_path in enumerate(images, 1):
    print(f"[{i}/{len(images)}] 处理 {image_path.name}...")
    
    try:
        output_dir = f"./batch_output/{image_path.stem}"
        result = splitter.process(str(image_path), output_dir)
        print(f"  ✓ 成功，检测到 {len(result['columns']['columns'])} 个栏\n")
    except Exception as e:
        print(f"  ✗ 失败：{e}\n")

print("批量处理完成！")
```

运行：
```bash
python batch_process.py
```

### 场景 3: 只获取栏边界（不裁剪）

如果你只需要知道栏的坐标，可以只执行到阶段 2：

```python
from answer_sheet_splitter import AnswerSheetSplitter
import os
import json

api_key = os.environ['QWEN_API_KEY']
splitter = AnswerSheetSplitter(
    api_key=api_key,
    expected_columns=None,
    base_url=os.environ.get('QWEN_API_BASE_URL')
)

# 阶段 0-2
preprocessed = splitter.stage0_preprocess("exam_sheet.png")
questions = splitter.stage1_clean_questions("exam_sheet.png", preprocessed)
columns = splitter.stage2_calculate_boundaries("exam_sheet.png", preprocessed, questions)

# 保存结果
with open("columns_only.json", "w") as f:
    json.dump(columns, f, indent=2)

print("栏边界：")
for col in columns['columns']:
    print(f"  栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")
```

### 场景 4: 调试时查看中间结果

```python
from answer_sheet_splitter import AnswerSheetSplitter
import os

api_key = os.environ['QWEN_API_KEY']
splitter = AnswerSheetSplitter(
    api_key=api_key,
    expected_columns=None,
    base_url=os.environ.get('QWEN_API_BASE_URL')
)

# 阶段 0: 预处理
print("=" * 60)
print("阶段 0: 预处理")
print("=" * 60)
preprocessed = splitter.stage0_preprocess("exam_sheet.png")
print(f"图像尺寸: {preprocessed['image_meta']['width']} × {preprocessed['image_meta']['height']}")
print(f"OCR 识别: {len(preprocessed['ocr_items'])} 个文本")
print(f"竖线检测: {len(preprocessed['vertical_lines'])} 条")

# 阶段 1: 清洗题号
print("\n" + "=" * 60)
print("阶段 1: 清洗题号")
print("=" * 60)
questions = splitter.stage1_clean_questions("exam_sheet.png", preprocessed)
print(f"保留题号: {len(questions['question_numbers'])} 个")
print(f"删除项目: {len(questions['removed_items'])} 个")

# 查看被删除的项目
print("\n被删除的项目（前 5 个）：")
for item in questions['removed_items'][:5]:
    print(f"  '{item['raw_text']}' - {item['reason']}")

# 阶段 2: 计算边界
print("\n" + "=" * 60)
print("阶段 2: 计算栏边界")
print("=" * 60)
columns = splitter.stage2_calculate_boundaries("exam_sheet.png", preprocessed, questions)
for col in columns['columns']:
    print(f"\n栏 {col['index']}:")
    print(f"  范围: [{col['x_left']}, {col['x_right']}]")
    print(f"  来源: {col['source_type']}")
    print(f"  理由: {col['reasoning']}")
```

---

## 疑难解答

### 问题 1: "ModuleNotFoundError: No module named 'paddleocr'"

**解决方案**：
```bash
pip install paddleocr
```

### 问题 2: "QWEN_API_KEY not found"

**解决方案**：
```bash
# 确认环境变量已设置
echo $QWEN_API_KEY  # Linux/Mac
echo %QWEN_API_KEY%  # Windows CMD

# 或直接在命令中传入
python answer_sheet_splitter.py exam.png --api-key $env:QWEN_API_KEY
```

### 问题 3: PaddleOCR 下载模型很慢

**解决方案**：
1. 使用科学上网工具
2. 或手动下载模型：https://github.com/PaddlePaddle/PaddleOCR/blob/release/2.7/doc/doc_ch/models_list.md
3. 将模型放到 `~/.paddleocr/` 目录

### 问题 4: "栏边界不准确"

**解决方案**：
1. 检查输出的 `stage2_columns.json`，查看 `reasoning` 字段
2. 如果 `source_type` 是 `"estimated"`，说明没检测到竖线
3. 尝试提高图片分辨率或对比度
4. 查看 `stage0_preprocessed.json` 中的 `vertical_lines`，确认是否检测到竖线

### 问题 5: "选择题选项被错误删除"

**解决方案**：
1. 查看 `stage1_questions.json` 中的 `removed_items`
2. 如果是跨栏选项被误删，可能是同栏判断阈值过大
3. 在 `answer_sheet_splitter.py` 的 `_get_stage1_prompt` 中调整阈值

---

## 下一步

- 阅读 [README.md](README.md) 了解更多功能
- 阅读 [API_DOCUMENTATION.md](API_DOCUMENTATION.md) 学习高级用法
- 运行 `python demo.py` 查看更多示例
- 根据需要调整参数优化效果

祝使用愉快！🎉
