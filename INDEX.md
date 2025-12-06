# 答题卡栏分割系统 - 文件索引

## 📦 完整文件列表

### 核心程序（必需）
1. [answer_sheet_splitter.py](computer:///mnt/user-data/outputs/answer_sheet_splitter.py) - 主程序（22 KB）
2. [requirements.txt](computer:///mnt/user-data/outputs/requirements.txt) - 依赖包列表（90 B）

### 配置文件
3. [config.example.py](computer:///mnt/user-data/outputs/config.example.py) - 配置模板（1.2 KB）
4. [.gitignore](computer:///mnt/user-data/outputs/.gitignore) - Git 忽略规则（506 B）

### 测试和演示
5. [test_setup.py](computer:///mnt/user-data/outputs/test_setup.py) - 环境测试脚本（5.1 KB）
6. [demo.py](computer:///mnt/user-data/outputs/demo.py) - 6 个使用示例（6.5 KB）

### 文档（推荐阅读）
7. [QUICKSTART.md](computer:///mnt/user-data/outputs/QUICKSTART.md) - 快速入门指南 ⭐ 新手必读（7.7 KB）
8. [README.md](computer:///mnt/user-data/outputs/README.md) - 项目说明文档（8.2 KB）
9. [API_DOCUMENTATION.md](computer:///mnt/user-data/outputs/API_DOCUMENTATION.md) - API 详细文档（13 KB）
10. [PROJECT_STRUCTURE.md](computer:///mnt/user-data/outputs/PROJECT_STRUCTURE.md) - 项目结构说明（6.5 KB）

---

## 🚀 快速开始（3 步）

### 第 1 步：下载所有文件
点击上面的链接逐个下载，或全选后批量下载。

### 第 2 步：安装依赖
```bash
pip install -r requirements.txt
```

### 第 3 步：运行测试
```bash
# PowerShell 示例（Windows）
$env:QWEN_API_KEY="your-qwen-api-key"
$env:QWEN_API_BASE_URL="https://dashscope.aliyuncs.com/compatible-mode/v1"
python test_setup.py
```

✅ 所有测试通过后，即可开始使用！

---

## 📚 文档阅读建议

### 我是新手 → 按此顺序阅读
1. [QUICKSTART.md](computer:///mnt/user-data/outputs/QUICKSTART.md) - 10 分钟上手
2. [README.md](computer:///mnt/user-data/outputs/README.md) - 了解工作原理
3. 运行 `python demo.py` - 查看实际示例

### 我要集成到项目中 → 重点阅读
1. [API_DOCUMENTATION.md](computer:///mnt/user-data/outputs/API_DOCUMENTATION.md) - 完整 API 文档
2. [demo.py](computer:///mnt/user-data/outputs/demo.py) - 代码示例
3. [answer_sheet_splitter.py](computer:///mnt/user-data/outputs/answer_sheet_splitter.py) - 源代码

### 我想了解架构 → 阅读这些
1. [README.md](computer:///mnt/user-data/outputs/README.md) - 三阶段工作原理
2. [PROJECT_STRUCTURE.md](computer:///mnt/user-data/outputs/PROJECT_STRUCTURE.md) - 项目结构
3. [answer_sheet_splitter.py](computer:///mnt/user-data/outputs/answer_sheet_splitter.py) - 源代码注释

---

## 💡 使用示例

### 命令行模式
```bash
python answer_sheet_splitter.py \
    exam_sheet.png \
    --output ./output
# 可选：覆盖环境变量提供的配置
# --api-key $env:QWEN_API_KEY --model $env:MODEL
```

### Python 库模式
```python
from answer_sheet_splitter import AnswerSheetSplitter

splitter = AnswerSheetSplitter(
    api_key="your-qwen-api-key",
    expected_columns=None,
    base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
)

result = splitter.process(
    "exam_sheet.png",
    "./output"
)

print(f"检测到 {len(result['columns']['columns'])} 个栏")
```

---

## 🔧 系统要求

- **Python**: 3.8+
- **依赖包**: 见 requirements.txt
- **API**: Qwen（OpenAI 兼容接口）API Key
- **硬盘**: 约 500 MB（包含 PaddleOCR 模型）
- **内存**: 建议 4 GB+

---

## 📊 工作流程

```
原始答题卡
    ↓
[阶段 0] PaddleOCR + OpenCV
    ├─ OCR 识别文本
    └─ 检测长竖线
    ↓
[阶段 1] Qwen（OpenAI 兼容）清洗题号
    ├─ 去除居中标题
    ├─ 去除同行小题
    └─ 去除同栏选择题选项
    ↓
[阶段 2] Qwen（OpenAI 兼容）计算边界
    ├─ 题号粗分栏
    ├─ 找竖线定位
    └─ 确定分割线
    ↓
[阶段 3] OpenCV 裁剪
    ↓
输出: column_0.png, column_1.png, ...
```

---

## 🎯 核心特性

✅ **智能题号识别**  
支持 `1.` / `(1)` / `第1题` / `A.` 等多种格式

✅ **自动去重**  
去除居中标题、同行小题、同栏选择题选项

✅ **精确分栏**  
结合竖线检测 + 题号分布，智能计算栏边界

✅ **视觉理解**  
利用 Qwen（OpenAI 兼容接口）处理复杂布局

✅ **可追溯性**  
每个决策都有 `reasoning` 说明，便于调试

---

## ❓ 常见问题速查

| 问题 | 解决方案 | 详见 |
|------|---------|------|
| 依赖安装失败 | `pip install -r requirements.txt` | QUICKSTART.md |
| API Key 错误 | 检查环境变量或命令行参数 | QUICKSTART.md |
| 栏边界不准 | 查看 stage2_columns.json 的 reasoning | README.md |
| 选项被误删 | 调整同栏判断阈值 | API_DOCUMENTATION.md |
| 处理速度慢 | 启用 GPU 或降低图片分辨率 | API_DOCUMENTATION.md |

---

## 📞 技术支持

- **文档**: 优先查阅上述 4 份文档
- **调试**: 运行 `python demo.py` 查看示例
- **测试**: 运行 `python test_setup.py` 检查环境
- **源码**: 查看 `answer_sheet_splitter.py` 中的注释

---

## 📄 License

MIT License - 可自由使用、修改、分发

---

## 🙏 致谢

- **PaddleOCR** - 开源 OCR 引擎
- **OpenCV** - 图像处理库
- **Qwen** - 视觉理解（OpenAI 兼容接口）

---

**Happy Splitting! 🎉**
