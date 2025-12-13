#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试大模型控制器功能
验证所有组件是否正常工作
"""

import sys
import io
from pathlib import Path

# 设置UTF-8输出
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

print("="*60)
print("qiegecore 大模型控制器测试")
print("="*60)

# 1. 检查文件是否存在
print("\n[1] 检查文件...")
required_files = [
    "llm/client.py",
    "qiegecore_llm_service.py",
    "qiegecore_llm_controller.py",
    "启动大模型控制器.bat",
    "LLM_CONTROLLER_GUIDE.md"
]

all_exist = True
for file in required_files:
    path = Path(file)
    if path.exists():
        print(f"  ✓ {file}")
    else:
        print(f"  ✗ {file} (缺失)")
        all_exist = False

if not all_exist:
    print("\n✗ 部分文件缺失，请检查安装")
    sys.exit(1)

# 2. 检查目录结构
print("\n[2] 检查目录结构...")
required_dirs = [
    "qiegecore/12_full_prompts_a",
    "qiegecore/13_full_prompts_b",
    "qiegecore/14_full_prompts_c",
    "qiegecore/4_stage_a_results",
    "qiegecore/6_stage_b_results",
    "qiegecore/8_stage_c_results"
]

for dir_path in required_dirs:
    path = Path(dir_path)
    if path.exists():
        print(f"  ✓ {dir_path}")
    else:
        print(f"  ! {dir_path} (不存在，将自动创建)")
        path.mkdir(parents=True, exist_ok=True)

# 3. 测试导入
print("\n[3] 测试模块导入...")
try:
    from llm.client import LLMClient
    print("  ✓ llm.client.LLMClient")
except Exception as e:
    print(f"  ✗ llm.client.LLMClient: {e}")

try:
    from qiegecore_llm_service import LLMService
    print("  ✓ qiegecore_llm_service.LLMService")
except Exception as e:
    print(f"  ✗ qiegecore_llm_service.LLMService: {e}")

# 4. 测试LLM客户端功能
print("\n[4] 测试LLM客户端功能...")
try:
    from llm.client import LLMClient
    
    # 测试JSON提取
    test_cases = [
        ('{"test": "value"}', True),
        ('```json\n{"test": "value"}\n```', True),
        ('Some text {"test": "value"} more text', True),
        ('[{"test": "value"}]', True),
        ('invalid json', False)
    ]
    
    for text, should_succeed in test_cases:
        try:
            result = LLMClient.extract_json(text)
            if should_succeed:
                print(f"  ✓ JSON提取成功: {text[:30]}...")
            else:
                print(f"  ! 预期失败但成功: {text[:30]}...")
        except ValueError:
            if not should_succeed:
                print(f"  ✓ 正确拒绝无效JSON: {text[:30]}...")
            else:
                print(f"  ✗ 提取失败: {text[:30]}...")
                
except Exception as e:
    print(f"  ✗ 测试失败: {e}")

# 5. 测试服务初始化
print("\n[5] 测试服务初始化...")
try:
    from qiegecore_llm_service import LLMService
    service = LLMService()
    print("  ✓ LLMService初始化成功")
    
    # 测试扫描功能
    pending = service.scan_pending_prompts()
    print(f"  ✓ 扫描功能正常")
    print(f"    - 阶段A待处理: {len(pending['stage_a'])} 个")
    print(f"    - 阶段B待处理: {len(pending['stage_b'])} 个")
    print(f"    - 阶段C待处理: {len(pending['stage_c'])} 个")
    
    # 测试统计功能
    stats = service.get_stats()
    print(f"  ✓ 统计功能正常")
    print(f"    - 已处理阶段A: {stats['stage_a']} 个")
    print(f"    - 已处理阶段B: {stats['stage_b']} 个")
    print(f"    - 已处理阶段C: {stats['stage_c']} 个")
    
    # 检查API配置
    ok, msg = service.check_api_config()
    print(f"  {'✓' if ok else '!'} API配置: {msg}")
    
except Exception as e:
    print(f"  ✗ 测试失败: {e}")
    import traceback
    traceback.print_exc()

# 6. 检查配置文件
print("\n[6] 检查配置文件...")
if Path("config.py").exists():
    print("  ✓ config.py 存在")
    try:
        import config
        if hasattr(config, 'QWEN_API_KEY'):
            key = config.QWEN_API_KEY
            if key and len(key) > 10:
                print(f"  ✓ QWEN_API_KEY已配置: {key[:10]}...{key[-10:]}")
            else:
                print("  ! QWEN_API_KEY为空或过短")
        else:
            print("  ! QWEN_API_KEY未设置")
            
        if hasattr(config, 'QWEN_API_BASE_URL'):
            print(f"  ✓ QWEN_API_BASE_URL: {config.QWEN_API_BASE_URL}")
        
        if hasattr(config, 'MODEL_NAME'):
            print(f"  ✓ MODEL_NAME: {config.MODEL_NAME}")
            
    except Exception as e:
        print(f"  ✗ 配置文件加载失败: {e}")
else:
    print("  ! config.py 不存在")
    print("    请复制 config.example.py 为 config.py 并填入配置")

# 总结
print("\n" + "="*60)
print("测试完成！")
print("="*60)
print("\n下一步:")
print("1. 如果config.py不存在，请复制config.example.py并配置API")
print("2. 运行: python start_qiegecore.py 启动基础服务")
print("3. 运行: python qiegecore_llm_controller.py 启动控制器")
print("4. 查看 LLM_CONTROLLER_GUIDE.md 获取使用指南")
print("\n" + "="*60 + "\n")

