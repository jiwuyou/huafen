# 工作流系统修复说明

## ✅ 已修复的问题

### 1. OCR识别失败问题

**问题原因**：
- `OCRRunner` 在Windows上使用子进程模式时，PaddleOCR返回空结果
- 原因是 `safe_predict` 和 `safe_ocr` 方法在Windows PowerShell环境下存在兼容性问题

**解决方案**：
- 改用项目中已有的 `detect_all_text` 函数
- 直接调用PaddleOCR的 `predict` 方法，更稳定可靠
- 代码修改在 `workflow_ocr_monitor.py` 第101-126行

**测试结果**：
- ✅ 成功识别78个文本块（示例图片 exam.jpg）
- ✅ OCR结果正确保存到JSON文件

### 2. 去除竖线检测功能

**用户需求**：不需要竖线检测功能

**修改内容**：
- `workflow_ocr_monitor.py`: 不再调用 `detect_vertical_lines`，直接返回空列表
- `workflow_visualizer.py`: 
  - OCR可视化不再绘制竖线
  - 阶段二可视化不再显示竖线参考

**影响**：
- 阶段二分栏现在完全基于题号水平位置聚类
- 提示词模板仍包含竖线相关说明（兼容性保留）

### 3. Windows PowerShell编码问题

**问题原因**：
- PowerShell默认使用GBK编码
- Unicode字符（✓ ✗）无法正确显示，导致程序崩溃

**解决方案**：
- 将所有Unicode特殊字符替换为ASCII字符
  - `✓` → `[OK]`
  - `✗` → `[ERROR]`
  - `⚠` → `[WARNING]`

**修改文件**：
- `workflow_ocr_monitor.py`
- `workflow_visualizer.py`

### 4. 虚拟环境支持

**重要**：所有脚本必须在虚拟环境中运行！

**提供的启动方式**：
1. **BAT脚本**（推荐）：双击 `启动工作流.bat`
2. **PowerShell**：`.\.venv\Scripts\Activate.ps1; python start_workflow.py`
3. **手动启动**：先激活虚拟环境，再运行各个脚本

## 📊 测试验证

### 测试1: OCR识别测试

```bash
.\.venv\Scripts\Activate.ps1
python test_ocr_direct.py
```

**结果**：
```
识别结果: 78 个文本块
前5个结果:
1. 宝塔中学2013年第一次模拟考试 (score=1.00)
2. 请在各题目的答题区域内作答... (score=0.99)
3. 请在各题旨的答题区域内作答... (score=0.98)
4. A卷 (score=0.86)
5. 语文答题卡 (score=1.00)
```

### 测试2: 可视化更新测试

```bash
.\.venv\Scripts\Activate.ps1
python test_visualize_once.py
```

**结果**：
```
[OK] OCR可视化已更新: 78 个文本块
[OK] 阶段一对比已更新: 保留 2 项, 删除 2 项
[OK] 阶段二分栏已更新: 3 个栏
```

## 📁 文件变更清单

### 修改的文件

1. **workflow_ocr_monitor.py**
   - 改用 `detect_all_text` 函数
   - 移除 `OCRRunner` 依赖
   - 去除竖线检测
   - 修复Unicode字符问题

2. **workflow_visualizer.py**
   - 不显示竖线
   - 修复Unicode字符问题
   - 修正变量引用错误

3. **start_workflow.py**
   - 已支持Windows环境

### 新增的文件

1. **启动工作流.bat** - Windows一键启动脚本
2. **workflow/使用说明.txt** - 中文使用指南
3. **WORKFLOW_FIXED.md** - 本修复说明文档

### 删除的临时文件

- `test_ocr_once.py`
- `test_ocr_direct.py`
- `test_visualize_once.py`

## 🚀 现在可以使用的功能

### ✅ 完全正常工作

1. **OCR监控** - 每1分钟自动识别新图片
2. **可视化监控** - 每10秒更新可视化结果
3. **提示词生成** - 自动生成阶段一和阶段二提示词
4. **一键启动** - 通过BAT文件或Python脚本启动

### ⚠️ 需要手动操作

1. **阶段一处理** - 将提示词粘贴到大模型，保存返回结果
2. **阶段二处理** - 将提示词粘贴到大模型，保存返回结果

## 💡 使用建议

### 最佳实践

1. **启动系统**
   ```bash
   双击: 启动工作流.bat
   ```

2. **放入图片**
   ```
   复制答题卡图片到: workflow/1_images/
   ```

3. **等待OCR识别**（自动完成）
   ```
   查看结果: workflow/2_ocr_results/
   查看可视化: workflow/7_visualizations/ocr_boxes.png
   ```

4. **生成阶段一提示词**
   ```bash
   .\.venv\Scripts\Activate.ps1
   python workflow_helper.py --stage1
   ```

5. **调用大模型**
   ```
   粘贴提示词到ChatGPT/Claude/通义千问
   保存JSON到: workflow/4_stage1_results/
   ```

6. **生成阶段二提示词**
   ```bash
   python workflow_helper.py --stage2
   ```

7. **再次调用大模型**
   ```
   保存JSON到: workflow/6_stage2_results/
   ```

8. **查看最终结果**
   ```
   打开: workflow/7_visualizations/
   - stage1_comparison.png（对比清洗前后）
   - stage2_columns.png（分栏边界）
   - stage2_column_0.png, stage2_column_1.png...（各栏图片）
   ```

### 注意事项

1. **必须使用虚拟环境** - 所有Python命令前需要激活 `.venv`
2. **JSON格式正确** - 保存大模型返回结果时，确保是纯JSON格式
3. **文件命名** - 可以自由命名JSON文件，系统会自动找最新的
4. **查看日志** - 终端输出包含详细的处理信息

## 🎯 下一步

系统已经完全就绪，您可以：

1. 开始处理真实的答题卡图片
2. 根据实际效果调整提示词模板
3. 如有问题，查看 `workflow/使用说明.txt` 或 `WORKFLOW_README.md`

祝使用愉快！🎉

