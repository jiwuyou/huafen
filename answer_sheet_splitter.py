#!/usr/bin/env python3
"""
答题卡栏分割系统 - 入口文件（重构后）
对外保持 `AnswerSheetSplitter` 类与 CLI 使用方式兼容。
内部逻辑已拆分到 `core/`、`llm/` 与 `prompts/`。
"""

import os
import argparse

from core.pipeline import AnswerSheetSplitter

__all__ = ["AnswerSheetSplitter"]


def main():
    parser = argparse.ArgumentParser(description="答题卡栏分割处理管道")
    parser.add_argument("image", help="输入图片路径")
    parser.add_argument("--output", default="./output", help="输出目录")
    parser.add_argument("--api_key", default=os.environ.get("QWEN_API_KEY"), help="LLM API Key (默认为环境变量 QWEN_API_KEY)")
    parser.add_argument("--base_url", default=os.environ.get("BASE_URL"), help="LLM Base URL，可选")
    parser.add_argument("--model", default=os.environ.get("MODEL"), help="LLM 模型名，可选")
    parser.add_argument("--expected-columns", type=int, default=None, help="预期栏数，可选")
    parser.add_argument("--ocr-backend", default="auto", choices=["auto", "paddle", "safe-ocr"], help="OCR 后端选择")

    args = parser.parse_args()
    api_key = args.api_key or os.environ.get("QWEN_API_KEY") or "LOCAL"

    splitter = AnswerSheetSplitter(
        api_key=api_key,
        expected_columns=args.expected_columns,
        base_url=args.base_url,
        model=args.model,
        ocr_backend=args.ocr_backend,
    )
    splitter.process(args.image, output_dir=args.output)


if __name__ == "__main__":
    main()