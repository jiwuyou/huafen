# 分栏工作流系统使用指南

## 📁 文件夹结构

工作流系统已创建以下目录结构：

```
workflow/
├── 1_images/              # 存放原始答题卡图片
├── 2_ocr_results/         # OCR识别结果（JSON格式）
├── 3_stage1_prompts/      # 阶段一提示词模板
├── 4_stage1_results/      # 阶段一大模型返回结果
├── 5_stage2_prompts/      # 阶段二提示词模板
├── 6_stage2_results/      # 阶段二大模型返回结果
└── 7_visualizations/      # 可视化输出
```

## 🚀 快速开始

### 方法一：一键启动（推荐）

```bash
python start_workflow.py
```

这将自动启动：
- OCR监控脚本（每1分钟扫描新图片）
- 可视化脚本（每10秒更新可视化）

### 方法二：分别启动

```bash
# 终端1：启动OCR监控
python workflow_ocr_monitor.py

# 终端2：启动可视化监控
python workflow_visualizer.py
```

## 📝 完整工作流程

### 步骤1：放入图片

将考试答题卡图片放入 `workflow/1_images/` 目录

支持格式：`.jpg`, `.jpeg`, `.png`, `.bmp`

### 步骤2：自动OCR识别

OCR监控脚本会每1分钟自动扫描新图片并进行识别。

识别结果保存到：`workflow/2_ocr_results/`

文件命名格式：`原图名_ocr_20231212_143000.json`

### 步骤3：生成阶段一提示词

```bash
python workflow_helper.py --stage1
```

这会：
1. 读取最新的OCR结果
2. 加载阶段一提示词模板
3. 生成完整提示词
4. 自动复制到剪贴板（如果安装了pyperclip）
5. 保存到 `stage1_prompt_output.txt`

### 步骤4：调用大模型（阶段一）

1. 将提示词粘贴到大模型AI（如ChatGPT、Claude、通义千问等）
2. 等待大模型返回JSON结果
3. 将返回的JSON保存到：`workflow/4_stage1_results/result_xxx.json`

**阶段一的目标**：
- 识别并保留题号、题目正文
- 删除页眉、页脚、水印、装订线标记等无关信息

### 步骤5：生成阶段二提示词

```bash
python workflow_helper.py --stage2
```

这会：
1. 读取OCR结果和阶段一结果
2. 生成阶段二提示词
3. 自动复制到剪贴板
4. 保存到 `stage2_prompt_output.txt`

### 步骤6：调用大模型（阶段二）

1. 将阶段二提示词粘贴到大模型AI
2. 等待返回分栏边界的JSON结果
3. 将返回的JSON保存到：`workflow/6_stage2_results/result_xxx.json`

**阶段二的目标**：
- 根据题号分布和竖线特征确定栏数
- 计算每个栏的精确边界（x_left, x_right）

### 步骤7：查看可视化结果

可视化脚本会每10秒自动更新以下内容：

**OCR结果可视化**：
- `workflow/7_visualizations/ocr_boxes.png` - 显示所有识别的文本框和竖线

**阶段一对比可视化**：
- `workflow/7_visualizations/stage1_kept.png` - 保留的内容（绿色）
- `workflow/7_visualizations/stage1_removed.png` - 删除的内容（红色叉）
- `workflow/7_visualizations/stage1_comparison.png` - 对比总览

**阶段二分栏可视化**：
- `workflow/7_visualizations/stage2_columns.png` - 栏边界线总览
- `workflow/7_visualizations/stage2_column_0.png` - 第1栏图片
- `workflow/7_visualizations/stage2_column_1.png` - 第2栏图片
- `workflow/7_visualizations/stage2_column_2.png` - 第3栏图片（如果有）

## 🔧 脚本说明

### workflow_ocr_monitor.py

**功能**：监控图片文件夹，自动进行OCR识别

**参数**：
```bash
python workflow_ocr_monitor.py [选项]

--images-dir    图片输入目录 (默认: workflow/1_images)
--output-dir    OCR结果输出目录 (默认: workflow/2_ocr_results)
--interval      扫描间隔（秒） (默认: 60)
```

**示例**：
```bash
# 每30秒扫描一次
python workflow_ocr_monitor.py --interval 30
```

### workflow_visualizer.py

**功能**：实时更新可视化输出

**参数**：
```bash
python workflow_visualizer.py [选项]

--ocr-dir       OCR结果目录 (默认: workflow/2_ocr_results)
--stage1-dir    阶段一结果目录 (默认: workflow/4_stage1_results)
--stage2-dir    阶段二结果目录 (默认: workflow/6_stage2_results)
--output-dir    可视化输出目录 (默认: workflow/7_visualizations)
--interval      更新间隔（秒） (默认: 10)
```

**示例**：
```bash
# 每5秒更新一次
python workflow_visualizer.py --interval 5
```

### workflow_helper.py

**功能**：辅助生成提示词，简化手动操作

**命令**：
```bash
# 生成阶段一提示词
python workflow_helper.py --stage1

# 生成阶段二提示词
python workflow_helper.py --stage2

# 查看工作流状态
python workflow_helper.py --status
```

### start_workflow.py

**功能**：一键启动所有服务

```bash
# 自动启动（Windows会打开新窗口）
python start_workflow.py

# 强制使用简单模式
python start_workflow.py --simple
```

## 📊 工作流程图

```
图片放入1_images/
    ↓
OCR监控自动识别 → 结果保存到2_ocr_results/
    ↓
运行workflow_helper.py --stage1 → 生成提示词
    ↓
粘贴到大模型AI → 返回JSON
    ↓
保存到4_stage1_results/
    ↓
运行workflow_helper.py --stage2 → 生成提示词
    ↓
粘贴到大模型AI → 返回JSON
    ↓
保存到6_stage2_results/
    ↓
可视化自动更新 → 查看7_visualizations/
```

## 💡 使用技巧

### 1. 安装pyperclip以启用自动复制

```bash
pip install pyperclip
```

安装后，`workflow_helper.py` 会自动将提示词复制到剪贴板。

### 2. 批量处理多张图片

将多张图片一次性放入 `workflow/1_images/`，OCR监控会按顺序依次处理。

### 3. 查看处理进度

```bash
python workflow_helper.py --status
```

这会显示各阶段已完成的文件数量。

### 4. 自定义提示词

编辑以下文件以自定义提示词：
- `workflow/3_stage1_prompts/prompt_template.txt`
- `workflow/5_stage2_prompts/prompt_template.txt`

### 5. 调试模式

如果需要查看详细日志，可以分别运行各个脚本：

```bash
# OCR监控（30秒扫描一次，便于调试）
python workflow_ocr_monitor.py --interval 30

# 可视化（5秒更新一次）
python workflow_visualizer.py --interval 5
```

## 🐛 常见问题

### Q1: OCR识别不到文本？

**A**: 检查以下几点：
1. 图片格式是否支持（jpg/png/bmp）
2. 图片是否太模糊或分辨率太低
3. 查看 `workflow/2_ocr_results/` 中的JSON文件，检查ocr_items是否为空

### Q2: 可视化没有更新？

**A**: 确认：
1. `workflow_visualizer.py` 是否在运行
2. 对应文件夹中是否有新的JSON文件
3. 检查终端输出是否有错误信息

### Q3: 大模型返回的不是JSON格式？

**A**: 可能原因：
1. 提示词可能需要调整，强调"只返回JSON，不要其他解释"
2. 有些大模型可能在JSON前后添加markdown代码块标记，手动去除```json和```
3. 确保保存的是纯JSON文本

### Q4: 分栏边界不准确？

**A**: 可以：
1. 检查 `workflow/2_ocr_results/` 中的竖线检测结果
2. 调整阶段二提示词中的参数（如长竖线阈值）
3. 在大模型提示词中提供更多上下文信息

### Q5: Windows下启动脚本闪退？

**A**: 
1. 使用 `python start_workflow.py` 而不是双击运行
2. 或者使用分别启动的方式，在cmd中运行各个脚本

## 📚 文件格式说明

### OCR结果JSON格式

```json
{
  "image_path": "完整路径",
  "image_name": "文件名",
  "timestamp": "2023-12-12 14:30:00",
  "image_meta": {
    "width": 2160,
    "height": 3000
  },
  "ocr_items": [
    {
      "text": "识别的文字",
      "cx": 100.5,
      "cy": 200.3,
      "box": [[x1,y1], [x2,y2], [x3,y3], [x4,y4]],
      "confidence": 0.98
    }
  ],
  "vertical_lines": [
    {
      "x": 720.0,
      "y1": 50.0,
      "y2": 2950.0,
      "length": 2900.0,
      "length_ratio": 0.967
    }
  ]
}
```

### 阶段一结果JSON格式

```json
{
  "kept_items": [...],
  "removed_items": [...],
  "summary": {
    "total_ocr_items": 120,
    "kept_count": 85,
    "removed_count": 35
  }
}
```

### 阶段二结果JSON格式

```json
{
  "column_count": 3,
  "columns": [
    {
      "index": 0,
      "x_left": 0,
      "x_right": 719,
      "width": 720,
      "source_type": "double_line"
    }
  ]
}
```

## 🎯 设计理念

这个工作流系统的设计遵循以下原则：

1. **自动化与人工结合**：
   - OCR识别和可视化自动化
   - 大模型处理需要人工介入（更灵活，成本可控）

2. **模块化设计**：
   - 每个脚本独立运行
   - 通过文件系统通信
   - 便于调试和自定义

3. **实时反馈**：
   - 可视化每10秒更新
   - 实时查看处理效果
   - 便于发现问题

4. **复用现有代码**：
   - 基于项目已有的OCR、可视化模块
   - 保持代码一致性
   - 减少维护成本

## 📞 获取帮助

如遇问题，请：
1. 查看本文档的常见问题部分
2. 检查终端输出的错误信息
3. 运行 `python workflow_helper.py --status` 查看状态
4. 查看项目主README.md了解核心模块

祝使用愉快！🎉

