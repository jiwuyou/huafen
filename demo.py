#!/usr/bin/env python3
"""
答题卡分割器 - 演示脚本
展示如何将分割器作为 Python 库使用
"""

import os
import json
from pathlib import Path
from answer_sheet_splitter import AnswerSheetSplitter


def demo_basic_usage():
    """演示 1: 基本用法"""
    print("=" * 60)
    print("演示 1: 基本用法")
    print("=" * 60)
    
    # 从环境变量获取 API Key
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        print("错误：请设置 QWEN_API_KEY 与 QWEN_API_BASE_URL 环境变量")
        return
    
    # 创建分割器
    splitter = AnswerSheetSplitter(
        api_key=api_key,
        expected_columns=None,  # 不预设栏数，交由模型判断
        base_url=base_url,
        model=model
    )
    
    # 处理答题卡
    # 使用仓库根目录的示例图片（例如 exam.jpg）
    repo_root = Path(__file__).resolve().parent.parent
    sample_image = repo_root / "exam.jpg"
    result = splitter.process(
        image_path=str(sample_image),  # 可替换为你的图片路径
        output_dir="./demo_output"
    )
    
    print("\n处理完成！")
    print(f"检测到 {len(result['columns']['columns'])} 个栏")


def demo_custom_params():
    """演示 2: 自定义参数"""
    print("\n" + "=" * 60)
    print("演示 2: 自定义参数")
    print("=" * 60)
    
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        return
    
    # 不预设栏数（示例）
    splitter = AnswerSheetSplitter(
        api_key=api_key,
        expected_columns=None,
        base_url=base_url,
        model=model
    )
    
    repo_root = Path(__file__).resolve().parent.parent
    sample_image = repo_root / "exam.jpg"
    result = splitter.process(
        image_path=str(sample_image),
        output_dir="./demo_output_3col"
    )
    
    print("\n处理完成！")


def demo_batch_processing():
    """演示 3: 批量处理"""
    print("\n" + "=" * 60)
    print("演示 3: 批量处理")
    print("=" * 60)
    
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        return

    splitter = AnswerSheetSplitter(api_key=api_key, expected_columns=None, base_url=base_url, model=model)
    
    # 假设有多张答题卡
    image_files = [
        "sheet_001.png",
        "sheet_002.png",
        "sheet_003.png"
    ]
    
    for i, image_path in enumerate(image_files):
        print(f"\n处理第 {i+1}/{len(image_files)} 张...")
        
        try:
            result = splitter.process(
                image_path=image_path,
                output_dir=f"./output_batch/{i+1:03d}"
            )
            print(f"✓ {image_path} 处理成功")
        except Exception as e:
            print(f"✗ {image_path} 处理失败：{e}")


def demo_access_intermediate_results():
    """演示 4: 访问中间结果"""
    print("\n" + "=" * 60)
    print("演示 4: 访问中间结果")
    print("=" * 60)
    
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        return

    splitter = AnswerSheetSplitter(api_key=api_key, expected_columns=None, base_url=base_url, model=model)
    
    # 只执行阶段 0（预处理）
    repo_root = Path(__file__).resolve().parent.parent
    sample_image = repo_root / "exam.jpg"
    preprocessed = splitter.stage0_preprocess(str(sample_image))
    
    print(f"\n阶段 0 结果：")
    print(f"  图像尺寸: {preprocessed['image_meta']['width']} × {preprocessed['image_meta']['height']}")
    print(f"  OCR 识别文本数: {len(preprocessed['ocr_items'])}")
    print(f"  检测到竖线数: {len(preprocessed['vertical_lines'])}")
    
    # 查看前 5 个 OCR 结果
    print(f"\n前 5 个 OCR 文本：")
    for item in preprocessed['ocr_items'][:5]:
        print(f"  '{item['text']}' at ({item['cx']:.0f}, {item['cy']:.0f})")
    
    # 查看竖线
    print(f"\n检测到的长竖线：")
    long_lines = [l for l in preprocessed['vertical_lines'] if l['length_ratio'] > 0.6]
    for line in long_lines:
        print(f"  x={line['x']:.0f}, 长度={line['length']:.0f}px ({line['length_ratio']:.1%})")


def demo_error_handling():
    """演示 5: 错误处理"""
    print("\n" + "=" * 60)
    print("演示 5: 错误处理")
    print("=" * 60)
    
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        return

    splitter = AnswerSheetSplitter(api_key=api_key, expected_columns=None, base_url=base_url, model=model)
    
    # 处理不存在的文件
    try:
        result = splitter.process("non_existent.png")
    except FileNotFoundError as e:
        print(f"✓ 正确捕获文件不存在错误：{e}")
    
    # 处理损坏的图片
    try:
        result = splitter.process("corrupted.png")
    except Exception as e:
        print(f"✓ 正确捕获图片损坏错误：{e}")


def demo_save_results():
    """演示 6: 保存和加载结果"""
    print("\n" + "=" * 60)
    print("演示 6: 保存和加载结果")
    print("=" * 60)
    
    api_key = os.environ.get('QWEN_API_KEY')
    base_url = os.environ.get('QWEN_API_BASE_URL')
    model = os.environ.get('MODEL') or 'qwen3-235b-a22b'
    if not api_key or not base_url:
        return

    splitter = AnswerSheetSplitter(api_key=api_key, expected_columns=None, base_url=base_url, model=model)
    repo_root = Path(__file__).resolve().parent.parent
    sample_image = repo_root / "exam.jpg"
    result = splitter.process(str(sample_image), "./demo_save")
    
    # 保存完整结果
    with open("./demo_save/full_result.json", "w", encoding="utf-8") as f:
        json.dump({
            "preprocessed": result["preprocessed"],
            "question_numbers": result["question_numbers"],
            "columns": result["columns"]
        }, f, ensure_ascii=False, indent=2)
    
    print("✓ 完整结果已保存到 full_result.json")
    
    # 加载结果
    with open("./demo_save/full_result.json", "r", encoding="utf-8") as f:
        loaded_result = json.load(f)
    
    print(f"✓ 结果已加载，包含 {len(loaded_result['columns']['columns'])} 个栏")


def main():
    """运行所有演示"""
    print("\n答题卡分割器 - 演示脚本\n")
    
    demos = [
        ("基本用法", demo_basic_usage),
        ("自定义参数", demo_custom_params),
        ("批量处理", demo_batch_processing),
        ("访问中间结果", demo_access_intermediate_results),
        ("错误处理", demo_error_handling),
        ("保存和加载结果", demo_save_results)
    ]
    
    print("可用的演示：")
    for i, (name, _) in enumerate(demos, 1):
        print(f"  {i}. {name}")
    
    print("\n选择要运行的演示（输入数字，0 运行全部，q 退出）：")
    choice = input("> ").strip()
    
    if choice.lower() == 'q':
        return
    
    try:
        if choice == '0':
            for name, demo_func in demos:
                try:
                    demo_func()
                except Exception as e:
                    print(f"\n✗ 演示 '{name}' 失败：{e}")
        else:
            idx = int(choice) - 1
            if 0 <= idx < len(demos):
                name, demo_func = demos[idx]
                demo_func()
            else:
                print("无效的选择")
    except ValueError:
        print("无效的输入")
    except KeyboardInterrupt:
        print("\n\n已取消")


if __name__ == "__main__":
    main()
