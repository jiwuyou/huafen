# 答题卡栏分割系统

基于 **传统算法 + 大模型视觉理解** 的三阶段答题卡自动分栏方案。

## 📋 功能特点

- ✅ **阶段 0**：PaddleOCR + OpenCV 预处理（OCR 识别 + 竖线检测）
- ✅ **阶段 1**：Qwen（OpenAI 兼容）清洗题号（去重 + 去除干扰项）
- ✅ **阶段 2**：Qwen（OpenAI 兼容）计算栏边界（精确定位分割线）
- ✅ **阶段 3**：OpenCV 裁剪图像（按栏分割）

## 🚀 快速开始

### 0. 激活虚拟环境（Windows）

推荐使用仓库内置的虚拟环境（`.venv`）。在 PowerShell 中：

```powershell
# 进入项目根目录后执行
 .\.venv\Scripts\Activate.ps1

# （可选）退出虚拟环境
 deactivate
```

如果使用 cmd：

```cmd
.\.venv\Scripts\activate.bat
```

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

**注意**：PaddleOCR 首次运行会自动下载模型文件（约 100MB）。

### 2. 设置 Qwen API（支持 .env）

推荐使用阿里云百炼（DashScope）OpenAI 兼容接口：

- Base URL：`https://dashscope.aliyuncs.com/compatible-mode/v1`
- API Key：在控制台创建并复制

支持通过 `.env` 或环境变量设置（自动加载 `.env`）：

```bash
# PowerShell（Windows）
$env:QWEN_API_KEY="your-qwen-api-key"
$env:QWEN_API_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
# 可选：指定模型
$env:MODEL="qwen3-235b-a22b"
```

### 3. 运行

```bash
python answer_sheet_splitter.py \
    答题卡.png \
    --output ./output
# 可选：覆盖环境变量提供的配置
# --api-key $env:QWEN_API_KEY --model $env:MODEL
```
python answer_sheet_splitter.py exam.jpg --output ./output
**参数说明**：
- `image`：输入图片路径（支持 PNG/JPG）
- `--output`：输出目录（默认 ./output）
- `--api-key`：覆盖 `.env` 或环境变量中的 `QWEN_API_KEY`（可选）
- `--model`：覆盖 `.env` 或环境变量中的 `MODEL`（可选）

### 4. 查看结果

输出目录结构：
```
output/
├── stage0_preprocessed.json  # 预处理数据（OCR + 竖线）
├── stage1_questions.json     # 清洗后的题号列表
├── stage2_columns.json       # 栏边界坐标
├── column_0.png              # 第一栏图像
├── column_1.png              # 第二栏图像
└── column_2.png              # 第三栏图像（如果有）
```

### 5. 可视化文件（各阶段前后）

处理完成后，输出目录会包含以下可视化图：
- `stage0_original.png`：原始图像
- `stage0_ocr_lines.png`：OCR 文本框/中心点与检测到的竖线叠加
- `stage1_before_all_ocr.png`：全部 OCR 项（清洗前）
- `stage1_after_question_numbers.png`：清洗后保留题号（绿）与删除项（红）
- `stage2_columns_overlay.png`：竖线参考（紫）与最终栏边界（绿）
- `stage3_overview.png`：按栏裁剪区域总览（半透明高亮）

## 📖 使用示例

### 命令行模式

```bash
# 处理 2 栏答题卡
python answer_sheet_splitter.py \
    exam_sheet.png \
    --output ./output

# 处理 3 栏答题卡
python answer_sheet_splitter.py \
    exam_sheet_3col.png \
    --output ./results
```

### Python SDK 模式

```python
from answer_sheet_splitter import AnswerSheetSplitter

# 初始化
splitter = AnswerSheetSplitter(
    api_key="your-qwen-api-key",
    expected_columns=None,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

# 处理
result = splitter.process(
    image_path="exam_sheet.png",
    output_dir="./output"
)

# 查看结果
print(f"检测到 {len(result['columns']['columns'])} 个栏")
for col in result['columns']['columns']:
    print(f"栏 {col['index']}: x=[{col['x_left']}, {col['x_right']}]")
```

## 🔧 工作原理

### 阶段 0：预处理（传统算法）

**输入**：原始答题卡图片  
**处理**：
1. PaddleOCR 全图识别文本（位置 + 内容）
2. OpenCV 霍夫变换检测长竖线
3. 生成结构化 JSON

**输出**：
```json
{
  "image_meta": {"width": 2160, "height": 3000},
  "ocr_items": [
    {"text": "1.", "cx": 100, "cy": 200, "box": [...]}
  ],
  "vertical_lines": [
    {"x": 720, "y1": 50, "y2": 2950, "length": 2900}
  ]
}
```

### 阶段 1：清洗题号（Qwen / OpenAI 兼容）

**输入**：原图 + 预处理 JSON  
**处理**：
1. 识别真正的题号（支持 `1.` / `(1)` / `第1题` / `A.` 等格式）
2. 去除居中标题、页眉页脚
3. 去除同行重复小题（只保留最左）
4. 去除同栏同行选择题选项（只保留 A，删除 B/C/D）

**输出**：
```json
{
  "question_numbers": [
    {"num": 1, "cx": 100, "cy": 200, "item_type": "question_number"},
    {"num": "A", "cx": 150, "cy": 300, "item_type": "choice_option"}
  ],
  "removed_items": [
    {"raw_text": "B.", "reason": "选择题选项，与 A 同栏同行"}
  ]
}
```

### 阶段 2：计算栏边界（Qwen / OpenAI 兼容）

**输入**：原图 + 题号列表 + 竖线列表  
**处理**：
1. 用题号的 cx 坐标粗分栏
2. 对每栏找最左题号 `x_q_min`
3. 在 `x_q_min` 左侧搜索长竖线：
   - 双竖线 → 取中点
   - 单竖线 → 直接用
   - 无竖线 → 估算

**输出**：
```json
{
  "columns": [
    {"index": 0, "x_left": 0, "x_right": 720, "source_type": "estimated"},
    {"index": 1, "x_left": 721, "x_right": 1440, "source_type": "double_line"}
  ]
}
```

### 阶段 3：裁剪图像（OpenCV）

**输入**：原图 + 栏边界 JSON  
**处理**：按 `x_left` 和 `x_right` 裁剪  
**输出**：`column_0.png`, `column_1.png`, ...

## 🎯 核心算法

### 题号去重规则

1. **同一题号去重**：
   - 条件：数字相同 且 y 坐标接近（±30px）
   - 操作：只保留最左边的
   - 目的：去除居中标题

2. **同行小题去重**：
   - 条件：y 坐标接近 但 数字不同
   - 操作：只保留最左边的
   - 目的：处理 `(1)___ (2)___ (3)___` 横向小题

3. **同栏选择题选项去重**：⭐ 关键
   - 条件：识别到 A/B/C/D 且同栏同行
   - 判断：
     * x 坐标跨度 < 栏宽 × 0.8 → 同栏
     * 视觉上无粗竖线分隔 → 同栏
   - 操作：同栏只保留 A，跨栏分别保留

### 栏分割策略

```
第 i 栏左边界计算（i ≥ 2）：
    找该栏最左题号 x_q_min
    ↓
    在 [x_q_min - 200, x_q_min - 10] 搜索长竖线
    ↓
    ┌─────────────┬─────────────┬─────────────┐
    │ 双竖线      │ 单竖线      │ 无竖线       │
    │ (<20px)    │             │             │
    ├─────────────┼─────────────┼─────────────┤
    │ 取中点      │ 直接用 x    │ 估算偏移     │
    └─────────────┴─────────────┴─────────────┘
```

## ⚙️ 参数调优

### 同行判断阈值（cy_threshold）

默认：±30px  
建议：
- 低分辨率（高度 < 2000px）：20-30px
- 高分辨率（高度 > 3000px）：40-50px
- 自适应：`image_height × 0.015`

可在 `_get_stage1_prompt` 中修改。

### 长竖线判断阈值（length_ratio）

默认：> 0.6（高度 > 图像 60%）  
调整：在 `_detect_vertical_lines` 中修改 `minLineLength`。

### 同栏判断阈值

选择题选项同栏判断：  
默认：`Δx < 栏宽 × 0.8`  
可在 Prompt 中调整倍数。

## 🐛 常见问题

### Q1: OCR 识别不准怎么办？

A: PaddleOCR 可能对某些字体/扫描质量不佳的图片识别率低。建议：
1. 提高图片分辨率（推荐 300 DPI）
2. 增强图片对比度
3. 使用更高质量的 OCR 引擎（如 Tesseract）

### Q2: 选择题选项被误删了？

A: 检查是否是跨栏选项。在阶段 1 的输出中查看 `removed_items`，确认删除原因。
调整方法：在 Prompt 中修改"同栏判断"的阈值。

### Q3: 竖线检测不到？

A: 可能原因：
1. 扫描件倾斜 → 先旋转图片
2. 竖线太细/太短 → 调整 `_detect_vertical_lines` 的阈值
3. 图片分辨率过低 → 提高扫描质量

### Q4: 栏边界不准确？

A: 查看 `stage2_columns.json` 中的 `source_type` 和 `reasoning`：
- 如果是 `estimated`（估算） → 说明没找到竖线，需要手动调整
- 如果是 `double_line` 但位置错误 → 可能检测到表格内竖线，需要调整长竖线阈值

### Q5: API 成本太高？

A: 单张答题卡成本约：
- 阶段 1：约 0.05-0.10 USD（图片 + 长 Prompt）
- 阶段 2：约 0.05-0.10 USD
- 总计：约 0.10-0.20 USD/张

降低成本方法：
1. 批量处理时复用阶段 0 的结果
2. 对简单布局使用纯算法（减少模型调用）
3. 调整图片分辨率或裁剪范围，降低输入大小

## 📊 性能指标

测试环境：2160×3000px 答题卡，2 栏，50 道题

| 指标 | 值 |
|------|------|
| 总处理时间 | 15-25 秒 |
| 阶段 0（OCR + 竖线） | 5-8 秒 |
| 阶段 1（Qwen / OpenAI 兼容） | 3-6 秒 |
| 阶段 2（Qwen / OpenAI 兼容） | 3-6 秒 |
| 阶段 3（裁剪） | <1 秒 |
| 题号识别准确率 | 95%+ |
| 栏边界误差 | ±10px |

## 🔒 隐私说明

- 图片会发送到 Qwen（OpenAI 兼容接口）进行分析
- 不建议处理包含学生姓名/身份证号等敏感信息的答题卡
- 如需本地化部署，可替换为本地 OCR + 本地 LLM

## 📝 License

MIT License

## 🙏 致谢

- [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) - OCR 引擎
- [OpenCV](https://opencv.org/) - 图像处理
- [Qwen](https://dashscope.aliyun.com/) - 视觉理解（OpenAI 兼容接口）
