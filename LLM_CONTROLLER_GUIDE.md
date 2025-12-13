# qiegecore 大模型控制器使用指南

## 快速开始

### 1. 配置千问API

复制配置文件模板：
```bash
cp config.example.py config.py
```

编辑 `config.py`，设置以下参数：
```python
QWEN_API_KEY = "your-api-key-here"  # 你的千问API密钥
QWEN_API_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL_NAME = "qwen3-235b-a22b"
```

### 2. 启动基础服务

```bash
python start_qiegecore.py
```

这将启动4个服务窗口：
- 解析监控（OCR + 横线检测）
- 提示词生成器
- 规则执行器
- 可视化器

### 3. 放入试卷图片

将试卷图片放入：
```
qiegecore/1_images/
```

系统会自动：
- 进行OCR识别
- 检测横线
- 生成阶段A提示词

### 4. 启动大模型控制器

**方式1（推荐）**：
```bash
python qiegecore_llm_controller.py
```

**方式2（Windows）**：
双击 `启动大模型控制器.bat`

### 5. 使用控制器菜单

控制器提供以下功能：

```
==================================================
       qiegecore 大模型控制面板
==================================================

待处理提示词统计:
  阶段A (文本补全): 2 个
  阶段B (语义判别): 1 个
  阶段C (兜底修复): 0 个

[1] 查看并处理阶段A提示词
[2] 查看并处理阶段B提示词
[3] 查看并处理阶段C提示词
[4] 批量处理所有待处理提示词
[5] 查看处理历史
[6] 检查API配置
[0] 退出
```

#### 典型工作流程：

1. 选择 `[1]` 查看阶段A提示词
2. 选择要处理的提示词文件（或选择A批量处理）
3. 系统自动调用千问API并保存结果
4. 返回主菜单，选择 `[2]` 处理阶段B
5. 重复上述步骤
6. 选择 `[3]` 处理阶段C（可选）

## 功能说明

### 逐个处理

选择某个阶段后，会显示待处理文件列表：
```
[1] exam_merged_20251213_143022_stage_a_prompt.txt
    创建时间: 2025-12-13 14:30:25
    大小: 15.2 KB

请选择要处理的提示词 (输入序号):
```

输入文件序号，系统会：
1. 读取提示词文件
2. 调用千问API
3. 智能提取JSON
4. 保存到对应的results目录
5. 更新处理状态

### 批量处理

- 在阶段菜单中选择 `[A]` 处理该阶段所有文件
- 在主菜单中选择 `[4]` 处理所有阶段所有文件

### 查看历史

选择 `[5]` 查看最近10条处理记录：
```
[1] 阶段A - exam_stage_a_result_20251213_143050.json
    时间: 2025-12-13 14:30:50
    大小: 12.3 KB
```

### 检查配置

选择 `[6]` 检查API配置是否正确：
```
✓ API配置正常

当前配置:
  API Key: sk-c1506c7...ba50a507
  Base URL: https://dashscope.aliyuncs.com/compatible-mode/v1
  模型: qwen3-235b-a22b
  最大重试次数: 3
  超时时间: 60秒
```

## 错误处理

### API调用失败

系统会自动重试3次，使用指数退避策略：
- 第1次失败：等待1秒后重试
- 第2次失败：等待2秒后重试
- 第3次失败：等待4秒后重试

如果仍然失败，会保存错误信息到错误日志。

### JSON提取失败

如果API返回的内容无法解析为JSON，系统会：
1. 保存原始响应到error文件
2. 记录错误信息
3. 提示用户检查

错误文件位置：
- `qiegecore/4_stage_a_results/error_*.txt`
- `qiegecore/6_stage_b_results/error_*.txt`
- `qiegecore/8_stage_c_results/error_*.txt`

### 重新处理文件

如果某个文件处理失败，可以：
1. 在菜单中重新选择该文件
2. 系统会再次尝试处理

## 高级配置

在 `config.py` 中可以调整以下参数：

```python
# LLM服务配置
LLM_TEMPERATURE = 0        # 温度参数（0=确定性，1=随机性）
LLM_MAX_RETRIES = 3        # 最大重试次数
LLM_TIMEOUT = 60           # 超时时间（秒）
```

## 目录结构

```
qiegecore/
├── 12_full_prompts_a/     # 阶段A提示词（输入）
├── 4_stage_a_results/     # 阶段A结果（输出）
├── 13_full_prompts_b/     # 阶段B提示词（输入）
├── 6_stage_b_results/     # 阶段B结果（输出）
├── 14_full_prompts_c/     # 阶段C提示词（输入）
├── 8_stage_c_results/     # 阶段C结果（输出）
└── .llm_service_state.json # 状态文件（自动生成）
```

## 常见问题

### Q: 如何获取千问API密钥？

A: 访问阿里云百炼平台（DashScope）：
   https://dashscope.aliyun.com/

### Q: 提示词太长会超时吗？

A: 默认超时时间为60秒，如果经常超时可以在config.py中增加LLM_TIMEOUT的值。

### Q: 可以使用其他大模型吗？

A: 可以！只要支持OpenAI兼容接口，修改config.py中的：
   - QWEN_API_BASE_URL（API地址）
   - MODEL_NAME（模型名称）

### Q: 如何查看处理进度？

A: 控制器会实时显示：
   - 当前处理的文件名
   - API调用状态
   - JSON提取结果
   - 保存位置

### Q: 批量处理会很贵吗？

A: 可以先逐个处理几个文件测试效果，确认无误后再批量处理。

## 优势对比

| 功能 | 手动复制粘贴 | 大模型控制器 |
|------|------------|------------|
| 操作便捷性 | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| 错误处理 | ❌ 需手动重试 | ✅ 自动重试 |
| 批量处理 | ❌ 需重复操作 | ✅ 一键批量 |
| 历史追踪 | ❌ 无 | ✅ 完整记录 |
| JSON提取 | ❌ 手动清理 | ✅ 智能提取 |
| 状态管理 | ❌ 需手动记录 | ✅ 自动管理 |

## 完整工作流程示例

```bash
# 1. 启动基础服务
python start_qiegecore.py

# 2. 放入图片
cp exam.jpg qiegecore/1_images/

# 等待几秒，系统自动生成提示词

# 3. 启动控制器
python qiegecore_llm_controller.py

# 4. 在菜单中操作：
#    - 选择[1]处理阶段A
#    - 选择[A]批量处理所有
#    - 等待完成后选择[B]返回
#    - 选择[2]处理阶段B
#    - 选择[A]批量处理所有
#    - 等待完成后选择[B]返回
#    - 选择[3]处理阶段C（可选）
#    - 选择[0]退出

# 5. 生成最终模板
python qiegecore_finalizer.py qiegecore/9_rule_system_results/最新文件.json

# 6. 查看结果
# 可视化图在: qiegecore/11_visualizations/
# 最终模板在: qiegecore/10_final_templates/
```

## 技术支持

如有问题，请查看：
- `qiegecore/README.txt` - 系统完整说明
- 错误日志文件
- 可视化结果图

祝使用愉快！ 🎉

