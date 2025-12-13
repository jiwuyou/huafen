================================================================================
                qiegecore - 空白题卡模板生成系统 - 快速指南
================================================================================

📋 系统概述

从试卷图片输入，自动生成空白题卡结构模板JSON。
采用"结构优先、规则确定"的设计原则，稳定可靠。

================================================================================

🚀 快速开始

1. 启动系统（在项目根目录运行）：
   python start_qiegecore.py
   
   或双击（Windows）：
   启动qiegecore.bat

2. 放入试卷图片
   - 将图片放入：qiegecore/1_images/
   - 支持格式：jpg, jpeg, png, bmp

3. 等待自动处理
   - 解析监控自动进行OCR和横线检测（三路输出）
   - 提示词生成器自动生成提示词文件

4. 使用大模型控制器（推荐方式）
   
   方式一：通过控制器菜单调用（推荐）
   - 运行：python qiegecore_llm_controller.py
   - 或双击（Windows）：启动大模型控制器.bat
   - 通过菜单查看待处理提示词
   - 选择要处理的提示词文件
   - 自动调用千问API并保存结果
   
   方式二：手动复制粘贴（传统方式）
   - 阶段A：打开 qiegecore/12_full_prompts_a/ 最新txt
     复制粘贴到大模型，保存JSON到 qiegecore/4_stage_a_results/
   - 阶段B：打开 qiegecore/13_full_prompts_b/ 最新txt
     复制粘贴到大模型，保存JSON到 qiegecore/6_stage_b_results/
   - 阶段C：打开 qiegecore/14_full_prompts_c/ 最新txt
     复制粘贴到大模型，保存JSON到 qiegecore/8_stage_c_results/

5. 生成最终模板
   cd 项目根目录
   python qiegecore_finalizer.py qiegecore/9_rule_system_results/最新文件.json

6. 查看结果
   - 最终模板：qiegecore/10_final_templates/
   - 可视化图：qiegecore/11_visualizations/

================================================================================

📁 目录结构

qiegecore/
├── 1_images/                      # 输入：试卷图片
├── 2_ocr_results/                 # 纯OCR结果
├── 2_layout_results/              # 纯横线检测结果
├── 2_merged_results/              # 合并结果（规则系统输入）
├── 3_stage_a_prompts/             # 阶段A提示词模板
├── 4_stage_a_results/             # 阶段A大模型返回结果（手动保存）
├── 5_stage_b_prompts/             # 阶段B提示词模板
├── 6_stage_b_results/             # 阶段B大模型返回结果（手动保存）
├── 7_stage_c_prompts/             # 阶段C提示词模板
├── 8_stage_c_results/             # 阶段C大模型返回结果（手动保存）
├── 9_rule_system_results/         # 规则系统处理结果
├── 10_final_templates/            # 最终输出：题卡模板JSON
├── 11_visualizations/             # 可视化结果（6层）
│   ├── ocr_overlay/               # OCR单独可视化
│   ├── lines_overlay/             # 横线单独可视化
│   ├── merged_overlay/            # OCR+横线叠加
│   ├── semantic_overlay/          # 语义标注可视化
│   ├── chunks_overlay/            # Chunk边界可视化
│   └── final_overlay/             # 最终模板可视化
├── 12_full_prompts_a/             # 阶段A完整提示词（自动生成）
├── 13_full_prompts_b/             # 阶段B完整提示词（自动生成）
├── 14_full_prompts_c/             # 阶段C完整提示词（自动生成）
├── README.txt                     # 本文件
└── 使用说明.txt                   # 详细说明

================================================================================

🎯 三阶段处理流程

阶段A：文本补全
- 目标：修复OCR识别噪声
- 输入：原始OCR结果
- 输出：修复后的文本
- 规则：只修文本，不改bbox，不做语义判断

阶段B：语义判别
- 目标：标注semantic_group和题号候选
- 输入：修复后的文本 + bbox
- 输出：语义标注（group_id, group_type, is_question_number）
- 规则：semantic_group = 不可拆最小答题单元

阶段C：兜底修复
- 目标：审查chunk边界，提出修复建议
- 输入：规则系统生成的chunks
- 输出：修复建议（merge/split/assign_id）
- 规则：只提建议，不直接修改

规则系统（自动执行）：
- 融合题号簇和semantic_group簇
- 用横线求块上边界，串联求下边界
- 输出chunk列表供阶段C审查

================================================================================

🔍 独立Layout子流水线（核心优势）

三路独立输出：
1. 纯OCR结果       → 2_ocr_results/
2. 纯横线检测结果   → 2_layout_results/
3. 合并结果         → 2_merged_results/

调试优势：
✅ OCR和横线检测完全解耦，可独立调参
✅ 问题定位精准：看Layer 1/2就知道是识别错还是融合错
✅ Regression友好：横线JSON可版本对比
✅ 参数调优高效：单独看横线图调试形态学参数

分层可视化（6层）：
- Layer 1: OCR bbox（蓝色框）
- Layer 2: 横线（红色线）
- Layer 3: OCR+横线叠加
- Layer 4: 语义标注（不同颜色）
- Layer 5: Chunk边界（绿色矩形）
- Layer 6: 最终模板区域

================================================================================

🤖 大模型自动调用（新功能）

使用大模型控制器可以自动调用千问API处理提示词，无需手动复制粘贴。

配置步骤：
1. 复制 config.example.py 为 config.py
2. 在config.py中设置：
   - QWEN_API_KEY: 你的千问API密钥
   - QWEN_API_BASE_URL: API地址
   - MODEL_NAME: 模型名称
   - LLM_MAX_RETRIES: 重试次数（默认3）
   - LLM_TIMEOUT: 超时时间（默认60秒）

启动控制器：
- 命令行：python qiegecore_llm_controller.py
- Windows：双击 启动大模型控制器.bat

控制器功能：
✅ 查看待处理提示词列表
✅ 逐个或批量处理提示词
✅ 自动调用千问API获取结果
✅ 智能提取JSON并保存
✅ 查看处理历史和统计
✅ API配置检查

工作流程：
1. 启动基础服务（start_qiegecore.py）
2. 放入试卷图片到 1_images/
3. 启动大模型控制器
4. 从菜单选择要处理的提示词
5. 系统自动调用API并保存结果
6. 重复处理阶段A/B/C
7. 运行finalizer生成最终模板

优势：
- 完全掌控调用时机
- 无需手动复制粘贴
- 自动重试和错误处理
- 处理历史追踪
- 节省时间和成本

================================================================================

⚙️ 配置参数

规则系统参数（qiegecore_rule_system.py）：
- y_merge_gap: 题号y重合判定阈值（默认3.0）
- attach_gap: 题号与group贴近判定阈值（默认5.0）
- padding_up: 题号上方安全间距（默认3.0）
- max_gap_up: 横线与题号最大允许距离（默认15.0）

横线检测参数（core/layout_lines.py）：
- min_line_length_ratio: 最小线长占图宽比例（默认0.3）
- angle_tolerance: 角度容差（默认5°）
- y_cluster_gap: y聚类合并阈值（默认3 px）
- morph_kernel_size: 形态学核大小（默认(50, 1)）

================================================================================

💡 使用提示

1. 建议大模型：
   - ChatGPT 4
   - Claude 3.5 Sonnet
   - 通义千问
   
2. 提示词长度：
   - 阶段A/B：通常<10000 tokens
   - 阶段C：较短，<5000 tokens

3. 调试建议：
   - 先查看可视化图，定位问题类型
   - OCR问题 → 调整OCR参数
   - 横线问题 → 调整layout参数
   - 融合问题 → 调整规则系统参数

4. 常见问题：
   - 横线检测过多 → 增大min_line_length_ratio
   - 题号被漏检 → 检查OCR参数
   - chunk切割不合理 → 调整attach_gap或y_merge_gap

================================================================================

📖 详细文档

查看 使用说明.txt 获取：
- 完整工作流说明
- 参数调优指南
- 故障排查方法
- 输出格式详解

================================================================================

🎉 祝使用愉快！

如有问题，请查看：
- 使用说明.txt（详细文档）
- 可视化图（qiegecore/11_visualizations/）
- 日志输出（终端窗口）

================================================================================

