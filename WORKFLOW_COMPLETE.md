# 工作流系统完整说明

## ✅ 最新更新（2023-12-12）

### 🎉 新增功能：自动生成完整提示词

不再需要手动运行 `workflow_helper.py`！系统现在会**自动监控并生成**完整的提示词文件。

## 📁 新增的文件夹

```
workflow/
├── 8_stage1_full_prompts/    ⭐新增 - 阶段一完整提示词（自动生成）
└── 9_stage2_full_prompts/    ⭐新增 - 阶段二完整提示词（自动生成）
```

## 🚀 完整的工作流程

### 自动化部分（无需人工干预）

1. **OCR监控** → 每1分钟扫描 `1_images/` 中的新图片
2. **OCR识别** → 自动识别文本，保存到 `2_ocr_results/`
3. **提示词生成** → 自动生成阶段一完整提示词，保存到 `8_stage1_full_prompts/`
4. **可视化更新** → 每10秒更新可视化结果

### 手动操作部分

5. **复制提示词** → 打开 `8_stage1_full_prompts/` 中的txt文件，复制全部内容
6. **调用大模型** → 粘贴到ChatGPT/Claude/通义千问等AI
7. **保存结果** → 将AI返回的JSON保存到 `4_stage1_results/`
8. **重复5-7** → 系统会自动生成阶段二提示词到 `9_stage2_full_prompts/`
9. **保存结果** → 将AI返回的JSON保存到 `6_stage2_results/`
10. **查看结果** → 在 `7_visualizations/` 查看所有可视化结果

## 🎯 新增的脚本

### `workflow_prompt_generator.py`

**功能**：自动监控OCR结果和阶段一结果，生成完整提示词

**特点**：
- 每10秒检查一次新文件
- 自动读取OCR结果JSON
- 自动读取提示词模板
- 自动替换占位符
- 自动生成完整提示词文件
- 文件名包含时间戳，易于识别

**生成的文件示例**：
```
8_stage1_full_prompts/exam_20251212_230240_stage1_prompt_20251212_230927.txt
9_stage2_full_prompts/exam_20251212_230240_stage2_prompt_20251212_230927.txt
```

## 📊 完整的目录结构

```
workflow/
├── 1_images/                  # 原始图片（手动放入）
├── 2_ocr_results/             # OCR结果（自动生成）
├── 3_stage1_prompts/          # 阶段一模板（预置）
├── 4_stage1_results/          # 阶段一结果（手动保存）
├── 5_stage2_prompts/          # 阶段二模板（预置）
├── 6_stage2_results/          # 阶段二结果（手动保存）
├── 7_visualizations/          # 可视化输出（自动更新）
├── 8_stage1_full_prompts/     # ⭐阶段一完整提示词（自动生成）
└── 9_stage2_full_prompts/     # ⭐阶段二完整提示词（自动生成）
```

## 🔄 数据流程图

```mermaid
graph TD
    A[放入图片到1_images] --> B[OCR监控扫描]
    B --> C[OCR识别]
    C --> D[保存到2_ocr_results]
    D --> E[提示词生成器检测]
    E --> F[生成完整提示词到8_stage1_full_prompts]
    F --> G[用户复制提示词]
    G --> H[粘贴到大模型AI]
    H --> I[AI返回JSON]
    I --> J[用户保存到4_stage1_results]
    J --> K[提示词生成器检测]
    K --> L[生成完整提示词到9_stage2_full_prompts]
    L --> M[用户复制提示词]
    M --> N[粘贴到大模型AI]
    N --> O[AI返回JSON]
    O --> P[用户保存到6_stage2_results]
    P --> Q[可视化自动更新]
    
    D --> R[可视化监控]
    J --> R
    P --> R
    R --> S[生成可视化图片到7_visualizations]
```

## 🎮 启动方式

### 方式一：一键启动（推荐）

```bash
双击：启动工作流.bat
```

**会启动3个服务窗口**：
1. OCR监控窗口
2. 可视化监控窗口
3. 提示词生成器窗口 ⭐新增

### 方式二：PowerShell启动

```powershell
.\.venv\Scripts\Activate.ps1
python start_workflow.py
```

### 方式三：分别启动（调试用）

```powershell
# 窗口1：OCR监控
.\.venv\Scripts\Activate.ps1
python workflow_ocr_monitor.py

# 窗口2：可视化监控
.\.venv\Scripts\Activate.ps1
python workflow_visualizer.py

# 窗口3：提示词生成器 ⭐新增
.\.venv\Scripts\Activate.ps1
python workflow_prompt_generator.py
```

## 💡 使用技巧

### 1. 提示词文件命名规则

文件名格式：`{原图名}_{类型}_prompt_{时间戳}.txt`

示例：
```
exam_20251212_230240_stage1_prompt_20251212_230927.txt
                      ↑                      ↑
                  原图时间戳              生成时间戳
```

### 2. 如何找到最新的提示词

- 系统会自动处理最新的文件
- 文件按时间戳排序，最新的在最后
- 也可以直接打开文件夹，按修改时间排序

### 3. 提示词内容包含什么

**阶段一完整提示词**包含：
- 提示词模板（任务说明、处理规则、输出格式）
- OCR识别的完整JSON数据（所有78个文本块）
- 总大小约2000行

**阶段二完整提示词**包含：
- 提示词模板（分栏规则、计算方法）
- 阶段一清洗后的数据
- 图片元信息

### 4. 为什么要保存完整提示词文件

- ✅ 便于追溯和调试
- ✅ 可以重新发送给大模型
- ✅ 可以对比不同版本的提示词效果
- ✅ 可以手动修改后再发送

## 🔧 技术细节

### 提示词生成器的工作原理

1. **监控模式**：每10秒检查一次新文件
2. **文件追踪**：使用Set记录已处理的文件路径
3. **模板替换**：使用字符串replace替换占位符
4. **JSON序列化**：使用json.dumps生成格式化的JSON
5. **文件命名**：包含原图名和时间戳，避免冲突

### 与其他脚本的集成

- **与OCR监控集成**：监控 `2_ocr_results/` 目录
- **与可视化集成**：独立运行，不影响可视化
- **与helper脚本的关系**：`workflow_helper.py` 仍然可用，但不再必需

## 📈 性能优化

- 使用文件时间戳判断最新文件
- 已处理文件记录在内存中，避免重复处理
- JSON加载和保存使用UTF-8编码
- 异常处理确保单个文件失败不影响整体

## 🐛 故障排除

### 提示词没有自动生成

**检查清单**：
1. ✅ `workflow_prompt_generator.py` 是否在运行
2. ✅ `2_ocr_results/` 中是否有新的JSON文件
3. ✅ `3_stage1_prompts/prompt_template.txt` 是否存在
4. ✅ 终端输出是否有错误信息

### 生成的提示词文件很大

- 正常现象！完整提示词包含所有OCR数据
- 阶段一约2000行（包含78个文本块的完整JSON）
- 可以直接复制，大模型可以处理

### 时间戳对不上

- 原图时间戳：OCR识别时的时间
- 生成时间戳：提示词生成时的时间
- 两者可能相差几秒到几分钟（取决于检查间隔）

## 🎉 总结

### 改进前 vs 改进后

**改进前**：
```
1. 放入图片
2. 等待OCR
3. 运行 workflow_helper.py --stage1 ❌手动
4. 复制生成的txt文件 ❌需要找文件
5. 粘贴到AI
6. 保存结果
7. 运行 workflow_helper.py --stage2 ❌手动
8. 重复4-6
```

**改进后**：
```
1. 放入图片
2. 等待OCR
3. 打开 8_stage1_full_prompts/ 文件夹 ✅自动生成
4. 复制txt文件内容 ✅一步完成
5. 粘贴到AI
6. 保存结果
7. 打开 9_stage2_full_prompts/ 文件夹 ✅自动生成
8. 重复4-6
```

### 优势

- ✅ 减少手动步骤
- ✅ 自动化程度更高
- ✅ 文件管理更清晰
- ✅ 便于追溯和调试
- ✅ 提示词内容更完整

## 📚 相关文档

- **快速开始**：`workflow/README.txt`
- **详细使用**：`workflow/使用说明.txt`
- **修复说明**：`WORKFLOW_FIXED.md`
- **完整指南**：`WORKFLOW_README.md`

祝使用愉快！🎉

