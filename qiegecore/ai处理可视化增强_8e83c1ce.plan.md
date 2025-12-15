---
name: AI处理可视化增强
overview: 为qiegecore大模型控制器的所有AI处理阶段（A/B/C）添加前后可视化功能，包括AI调用前的输入可视化和AI调用后的结果对比可视化。
todos:
  - id: create-visualizer
    content: 创建qiegecore_ai_visualizer.py可视化工具模块
    status: pending
  - id: implement-before
    content: 实现AI调用前的可视化函数（visualize_before_ai）
    status: pending
    dependencies:
      - create-visualizer
  - id: implement-after
    content: 实现AI调用后的可视化函数（visualize_after_ai）
    status: pending
    dependencies:
      - create-visualizer
  - id: implement-compare
    content: 实现前后对比可视化函数（visualize_comparison）
    status: pending
    dependencies:
      - implement-before
      - implement-after
  - id: integrate-service
    content: 修改qiegecore_llm_service.py集成可视化调用
    status: pending
    dependencies:
      - implement-compare
  - id: update-controller
    content: 更新qiegecore_llm_controller.py添加可视化查看功能
    status: pending
    dependencies:
      - integrate-service
  - id: test-all-stages
    content: 测试阶段A/B/C的完整可视化流程
    status: pending
    dependencies:
      - update-controller
---

# AI处理全流程可视化增强计划

## 📋 需求总结

为 **qiegecore大模型控制器** 的所有AI处理阶段添加完整的可视化功能：

- ✅ **时机**：AI调用前 + AI调用后（双向可视化）
- ✅ **内容**：处理前后对比 + 图像标注 + JSON数据
- ✅ **范围**：阶段A（文本补全）+ 阶段B（语义判别）+ 阶段C（兜底修复）

## 🎯 实施步骤

### 1. 创建可视化工具模块

创建 [`qiegecore_ai_visualizer.py`](qiegecore_ai_visualizer.py) 作为专门的AI处理可视化工具，包含：

**核心功能**：

- `visualize_before_ai()` - AI调用前：绘制原始OCR文本框+内容
- `visualize_after_ai()` - AI调用后：绘制AI处理结果
- `visualize_comparison()` - 生成前后对比图（并排或上下）
- `save_annotated_json()` - 保存带元数据的JSON文件

**可视化目录结构**（在 `qiegecore/11_visualizations/` 下新增）：

```
11_visualizations/
├── ai_stage_a_before/    # 阶段A - AI调用前
├── ai_stage_a_after/     # 阶段A - AI调用后
├── ai_stage_a_compare/   # 阶段A - 前后对比
├── ai_stage_b_before/    # 阶段B - AI调用前
├── ai_stage_b_after/     # 阶段B - AI调用后
├── ai_stage_b_compare/   # 阶段B - 前后对比
├── ai_stage_c_before/    # 阶段C - AI调用前
├── ai_stage_c_after/     # 阶段C - AI调用后
└── ai_stage_c_compare/   # 阶段C - 前后对比
```

### 2. 修改LLM服务类

修改 [`qiegecore_llm_service.py`](qiegecore_llm_service.py) 的 `process_prompt()` 方法：

**关键位置**（第154-236行）：

- **AI调用前**（第177行之前）：
  ```python
  # 解析提示词中的图像路径和OCR数据
  image_path = self._resolve_image_path(file_path, prompt_text)
  ocr_data = self._extract_ocr_from_prompt(prompt_text)
  
  # 可视化AI输入
  from qiegecore_ai_visualizer import AIVisualizer
  visualizer = AIVisualizer()
  visualizer.visualize_before_ai(image_path, ocr_data, stage, file_path.stem)
  ```

- **AI调用后**（第218行之后）：
  ```python
  # 保存JSON结果后，立即可视化
  visualizer.visualize_after_ai(image_path, json_data, stage, file_path.stem)
  
  # 生成前后对比图
  visualizer.visualize_comparison(ocr_data, json_data, image_path, stage, file_path.stem)
  ```


### 3. 实现可视化绘制逻辑

参考 [`detect_and_visualize_all_text.py`](detect_and_visualize_all_text.py) 的绘制方法：

**阶段A（文本补全）**：

- Before: 绘制所有原始OCR文本框（绿色）
- After: 高亮显示保留的文本（蓝色）+ 删除的文本（红色划线）
- Compare: 并排显示，添加统计信息（保留数/删除数）

**阶段B（语义判别）**：

- Before: 显示阶段A清洗后的文本
- After: 用不同颜色标记不同chunk（题号、主干、选项等）
- Compare: 展示语义分组的边界框

**阶段C（兜底修复）**：

- Before: 显示阶段B的chunk结构
- After: 标注修复后的chunk（修改处用橙色高亮）
- Compare: 并排对比，突出显示差异

### 4. 集成到控制器菜单

修改 [`qiegecore_llm_controller.py`](qiegecore_llm_controller.py)：

- 在主菜单添加选项 `[12] 查看可视化结果`
- 实现浏览和打开可视化图像的功能
- 在处理完成后提示用户查看可视化结果

### 5. 测试和验证

- 使用现有的提示词文件测试三个阶段
- 验证可视化图像正确生成
- 确认JSON数据完整保存
- 检查中文字体显示正常（使用PIL + 微软雅黑）

## 📝 关键技术点

1. **图像路径解析**：从提示词文本中提取 `"source"` 或 `"path"` 字段
2. **OCR数据提取**：解析提示词中的JSON结构（ocr_items）
3. **中文字体支持**：使用PIL + ImageFont加载系统中文字体
4. **颜色方案**：

   - 原始OCR：绿色 (0,255,0)
   - AI保留：蓝色 (255,0,0)
   - AI删除：红色划线 (0,0,255)
   - chunk边界：随机色彩或类别色

5. **对比布局**：使用numpy拼接图像（水平或垂直）

## 📦 涉及文件

- **新建**：`qiegecore_ai_visualizer.py` （约300-400行）
- **修改**：`qiegecore_llm_service.py` （process_prompt方法，约20行新增代码）
- **修改**：`qiegecore_llm_controller.py` （新增菜单项和查看功能，约50行）
- **参考**：`detect_and_visualize_all_text.py` （可视化绘制模板）

## ✅ 预期效果

完成后，每次AI处理都会自动生成：

1. `*_before.png` - AI调用前的输入数据可视化
2. `*_after.png` - AI调用后的结果可视化  
3. `*_compare.png` - 前后对比图，直观展示AI的处理效果
4. JSON结果文件带有完整的元数据和时间戳