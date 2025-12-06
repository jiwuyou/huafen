# 项目文件结构说明

```
answer_sheet_splitter/
│
├── answer_sheet_splitter.py   # 主程序（核心代码）
├── requirements.txt            # 依赖包列表
├── config.example.py           # 配置文件示例
├── test_setup.py               # 环境测试脚本
├── demo.py                     # 演示脚本（6 个示例）
│
├── README.md                   # 项目说明文档
├── QUICKSTART.md               # 快速入门指南（10 分钟上手）
├── API_DOCUMENTATION.md        # API 详细文档
├── PROJECT_STRUCTURE.md        # 本文件
│
└── .gitignore                  # Git 忽略文件
```

## 文件说明

### 核心文件

#### `answer_sheet_splitter.py`（主程序）
**大小**: ~22 KB  
**功能**: 完整的三阶段答题卡栏分割系统

**包含的类和方法**:
```python
class AnswerSheetSplitter:
    # 主方法
    process()                    # 完整流程（阶段 0-3）
    
    # 分阶段方法
    stage0_preprocess()          # 预处理（OCR + 竖线检测）
    stage1_clean_questions()     # 清洗题号（Qwen/OpenAI 兼容接口）
    stage2_calculate_boundaries() # 计算栏边界（Qwen/OpenAI 兼容接口）
    stage3_crop_columns()        # 裁剪图像
    
    # 工具方法
    _detect_vertical_lines()     # 检测竖线
    _get_stage1_prompt()         # 生成阶段 1 Prompt
    _get_stage2_prompt()         # 生成阶段 2 Prompt
    _extract_json_from_response() # 解析模型响应中的 JSON
```

**用法**:
```bash
# 命令行模式
python answer_sheet_splitter.py exam.png --output ./output

# Python 库模式
from answer_sheet_splitter import AnswerSheetSplitter
splitter = AnswerSheetSplitter(api_key="...", expected_columns=None, base_url="https://dashscope.aliyuncs.com/compatible-mode/v1")
result = splitter.process("exam.png")
```

#### `requirements.txt`（依赖包）
**大小**: ~90 B  
**内容**:
- paddleocr >= 2.7.0
- opencv-python >= 4.8.0
- numpy >= 1.24.0
- openai >= 2.0.0
- scikit-learn >= 1.3.0

**安装**:
```bash
pip install -r requirements.txt
```

### 配置文件

#### `config.example.py`（配置示例）
**大小**: ~1.2 KB  
**功能**: 提供可配置的参数示例

**主要配置项**:
- API Key 配置
- 模型参数（模型名称、Token 限制）
- OCR 参数（语言、GPU 加速）
- 图像处理参数（竖线检测阈值）
- 题号清洗参数（同行判断阈值）
- 调试选项

**使用方法**:
```bash
# 1. 复制配置文件
cp config.example.py config.py

# 2. 编辑配置
vim config.py

# 3. 在代码中导入
from config import QWEN_API_KEY, DEFAULT_COLUMNS
```

### 测试和演示

#### `test_setup.py`（环境测试）
**大小**: ~5.1 KB  
**功能**: 验证环境配置是否正确

**测试项目**:
1. ✓ 检查依赖包
2. ✓ 检查 PaddleOCR
3. ✓ 检查 OpenCV
4. ✓ 检查 Qwen API
5. ✓ 检查文件权限

**运行**:
```bash
python test_setup.py
```

**输出示例**:
```
测试总结
==============================
依赖包              ✓ 通过
PaddleOCR           ✓ 通过
OpenCV              ✓ 通过
Qwen API            ✓ 通过
文件权限            ✓ 通过

总计：5/5 项测试通过
🎉 环境配置完成！
```

#### `demo.py`（演示脚本）
**大小**: ~6.5 KB  
**功能**: 6 个实用示例

**包含的演示**:
1. 基本用法
2. 自定义参数（3 栏）
3. 批量处理
4. 访问中间结果
5. 错误处理
6. 保存和加载结果

**运行**:
```bash
python demo.py
```

### 文档

#### `README.md`（主文档）
**大小**: ~8.2 KB  
**内容**:
- 功能特点
- 快速开始
- 工作原理（三阶段详解）
- 核心算法
- 参数调优
- 常见问题
- 性能指标
- 隐私说明

**适合**: 想要全面了解项目的用户

#### `QUICKSTART.md`（快速入门）
**大小**: ~7.7 KB  
**内容**:
- 环境准备（5 分钟）
- 第一次运行（3 分钟）
- Python 代码使用（2 分钟）
- 常见场景示例
- 疑难解答

**适合**: 想要快速上手的新用户

#### `API_DOCUMENTATION.md`（API 文档）
**大小**: ~13 KB  
**内容**:
- AnswerSheetSplitter 类详解
- 所有方法的参数和返回值
- 数据结构详解
- 错误处理
- 最佳实践
- 性能优化
- 常见问题

**适合**: 需要集成到自己项目中的开发者

#### `PROJECT_STRUCTURE.md`（本文件）
**大小**: ~3.5 KB  
**内容**: 项目文件结构和说明

## 使用建议

### 新手用户
1. 先运行 `python test_setup.py` 验证环境
2. 阅读 `QUICKSTART.md` 快速上手
3. 运行 `python demo.py` 查看示例
4. 尝试处理自己的答题卡

### 进阶用户
1. 阅读 `README.md` 了解工作原理
2. 阅读 `API_DOCUMENTATION.md` 学习高级用法
3. 根据需要修改 `config.example.py`
4. 集成到自己的项目中

### 开发者
1. 阅读 `answer_sheet_splitter.py` 源代码
2. 根据需要修改 Prompt（`_get_stage1_prompt` 和 `_get_stage2_prompt`）
3. 调整阈值参数（`_detect_vertical_lines`）
4. 扩展功能（如增加新的栏分割策略）

## 输出文件说明

运行程序后，会在输出目录生成以下文件：

```
output/
├── stage0_preprocessed.json  # 预处理结果
│   ├── image_meta            # 图像元数据
│   ├── ocr_items             # OCR 识别结果
│   └── vertical_lines        # 竖线检测结果
│
├── stage1_questions.json     # 题号清洗结果
│   ├── question_numbers      # 保留的题号
│   ├── removed_items         # 删除的项目
│   └── summary               # 统计信息
│
├── stage2_columns.json       # 栏边界计算结果
│   ├── columns               # 每栏的坐标
│   │   ├── index             # 栏索引
│   │   ├── x_left            # 左边界
│   │   ├── x_right           # 右边界
│   │   ├── source_type       # 来源类型
│   │   └── reasoning         # 计算理由
│   └── summary               # 统计信息
│
├── column_0.png              # 第一栏图像
├── column_1.png              # 第二栏图像
└── column_2.png              # 第三栏图像（如果有）
```

## 技术栈

- **OCR**: PaddleOCR 2.7+
- **图像处理**: OpenCV 4.8+
- **数值计算**: NumPy 1.24+
- **LLM/视觉理解**: Qwen（OpenAI 兼容接口）
- **聚类**: scikit-learn 1.3+

## 许可证

MIT License

## 支持

如有问题，请检查：
1. `QUICKSTART.md` 的"疑难解答"部分
2. `README.md` 的"常见问题"部分
3. `API_DOCUMENTATION.md` 的"常见问题"部分
