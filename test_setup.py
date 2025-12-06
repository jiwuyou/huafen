#!/usr/bin/env python3
"""
答题卡分割器 - 测试脚本
用于验证环境配置是否正确
"""

import sys
import os


def load_env_file(env_path: str = ".env") -> None:
    """从 .env 文件加载环境变量（不依赖 python-dotenv）。

    - 仅在变量未设置时填充，避免覆盖现有环境。
    - 支持简单的 KEY=VALUE 格式，忽略以 '#' 开头的注释与空行。
    - 去除包裹在单引号/双引号的值。
    """
    try:
        if not os.path.exists(env_path):
            return
        loaded = 0
        with open(env_path, "r", encoding="utf-8") as f:
            for line in f:
                raw = line.strip()
                if not raw or raw.startswith("#"):
                    continue
                if "=" not in raw:
                    continue
                key, value = raw.split("=", 1)
                key = key.strip()
                value = value.strip()
                # 去掉首尾引号
                if (value.startswith("\"") and value.endswith("\"")) or (
                    value.startswith("'") and value.endswith("'")
                ):
                    value = value[1:-1]
                # 仅在未设置时填充
                if key and key not in os.environ:
                    os.environ[key] = value
                    loaded += 1
        if loaded:
            print(f"已从 .env 加载 {loaded} 个环境变量")
    except Exception as e:
        print(f"⚠️ 加载 .env 失败：{e}")


def test_imports():
    """测试依赖包是否正确安装"""
    print("=" * 60)
    print("测试 1: 检查依赖包")
    print("=" * 60)
    
    packages = {
        'cv2': 'opencv-python',
        'numpy': 'numpy',
        'paddleocr': 'paddleocr',
        'openai': 'openai',
        'sklearn': 'scikit-learn'
    }
    
    failed = []
    for module, package in packages.items():
        try:
            __import__(module)
            print(f"✓ {package:20s} 已安装")
        except ImportError:
            print(f"✗ {package:20s} 未安装")
            failed.append(package)
    
    if failed:
        print(f"\n请安装缺失的包：pip install {' '.join(failed)}")
        return False
    
    print("\n✓ 所有依赖包已正确安装")
    return True


def test_ocr():
    """测试 PaddleOCR 是否可用"""
    print("\n" + "=" * 60)
    print("测试 2: 检查 PaddleOCR")
    print("=" * 60)
    
    try:
        from paddleocr import PaddleOCR
        print("正在初始化 PaddleOCR（首次运行会下载模型）...")
        ocr = PaddleOCR(use_angle_cls=True, lang='ch')
        print("✓ PaddleOCR 初始化成功")
        return True
    except Exception as e:
        print(f"✗ PaddleOCR 初始化失败：{e}")
        return False


def test_opencv():
    """测试 OpenCV 是否可用"""
    print("\n" + "=" * 60)
    print("测试 3: 检查 OpenCV")
    print("=" * 60)
    
    try:
        import cv2
        import numpy as np
        
        # 创建测试图像
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        
        print("✓ OpenCV 工作正常")
        return True
    except Exception as e:
        print(f"✗ OpenCV 测试失败：{e}")
        return False


def test_qwen_api():
    """测试 Qwen OpenAI 兼容 API 配置"""
    print("\n" + "=" * 60)
    print("测试 4: 检查 Qwen API")
    print("=" * 60)

    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'

    if not api_key:
        print("✗ 未设置 QWEN_API_KEY 环境变量")
        print("  请运行：$env:QWEN_API_KEY='your-api-key' 或设置系统环境变量")
        return False

    if not base_url:
        print("✗ 未设置 QWEN_API_BASE_URL 环境变量")
        print("  例如：https://dashscope.aliyuncs.com/compatible-mode/v1")
        return False

    print(f"✓ API Key 已设置：{api_key[:12]}... | Base URL: {base_url}")

    # 测试连接（简易）
    try:
        from openai import OpenAI
        client = OpenAI(api_key=api_key, base_url=base_url)
        print("  正在测试 API 连接...")
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "ping"}],
            temperature=0
        )
        text = resp.choices[0].message.content
        print(f"✓ API 连接成功，返回：{text[:30]}...")
        return True
    except Exception as e:
        print(f"✗ API 连接失败：{e}")
        return False


def test_file_permissions():
    """测试文件读写权限"""
    print("\n" + "=" * 60)
    print("测试 5: 检查文件权限")
    print("=" * 60)
    
    try:
        # 测试写入
        test_file = "./test_write.tmp"
        with open(test_file, 'w') as f:
            f.write("test")
        
        # 测试读取
        with open(test_file, 'r') as f:
            content = f.read()
        
        # 删除测试文件
        os.remove(test_file)
        
        print("✓ 文件读写权限正常")
        return True
    except Exception as e:
        print(f"✗ 文件权限测试失败：{e}")
        return False


def main():
    """运行所有测试"""
    # 优先加载 .env（不覆盖已有环境）
    load_env_file()
    print("\n答题卡分割器 - 环境测试")
    print(f"Python 版本: {sys.version}\n")
    
    tests = [
        ("依赖包", test_imports),
        ("PaddleOCR", test_ocr),
        ("OpenCV", test_opencv),
        ("Qwen API", test_qwen_api),
        ("文件权限", test_file_permissions)
    ]
    
    results = []
    for name, test_func in tests:
        try:
            result = test_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n✗ 测试 '{name}' 出现异常：{e}")
            results.append((name, False))
    
    # 输出总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{name:20s} {status}")
    
    print(f"\n总计：{passed}/{total} 项测试通过")
    
    if passed == total:
        print("\n🎉 环境配置完成！可以开始使用答题卡分割器了。")
        print("\n快速开始：")
        print("  python answer_sheet_splitter.py 答题卡.png --api-key YOUR_KEY")
    else:
        print("\n⚠️  请修复失败的测试项后再使用。")
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
