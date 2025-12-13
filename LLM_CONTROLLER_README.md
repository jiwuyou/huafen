# qiegecore 大模型控制器

通过交互式菜单手动选择并自动调用千问API处理提示词。

## 快速开始

### 1. 配置API
```bash
# 如果没有config.py
cp config.example.py config.py

# 编辑config.py，设置：
# QWEN_API_KEY = "your-api-key"
```

### 2. 测试安装
```bash
python test_llm_controller.py
```

### 3. 启动基础服务
```bash
python start_qiegecore.py
```

### 4. 放入图片
```bash
cp exam.jpg qiegecore/1_images/
```

### 5. 启动控制器
```bash
python qiegecore_llm_controller.py
```
或双击：`启动大模型控制器.bat` (Windows)

### 6. 使用菜单处理提示词
- 选择 [1] 处理阶段A
- 选择 [A] 批量处理
- 等待完成
- 重复处理阶段B和C

## 文档

- 📖 **详细指南**: [LLM_CONTROLLER_GUIDE.md](LLM_CONTROLLER_GUIDE.md)
- 📋 **实施总结**: [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)
- 🔧 **系统说明**: [qiegecore/README.txt](qiegecore/README.txt)

## 特性

✅ 手动菜单控制  
✅ 自动调用千问API  
✅ 智能JSON提取  
✅ 自动重试机制  
✅ 批量处理支持  
✅ 历史记录追踪  

## 支持

遇到问题？
1. 运行 `python test_llm_controller.py` 检查
2. 查看错误日志文件
3. 阅读 [LLM_CONTROLLER_GUIDE.md](LLM_CONTROLLER_GUIDE.md)

