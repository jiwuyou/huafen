#!/usr/bin/env python3
"""
单元测试：验证阶段 0（OCR + 竖线检测）是否产出 OCR 文本。

依赖：本仓库根目录存在示例图片 `exam.jpg`。
说明：使用离线模式（api_key='LOCAL'）避免调用 Qwen，
      Windows 上默认使用 `safe-ocr` 后端以提升稳定性。
"""

import unittest
from pathlib import Path

from answer_sheet_splitter import AnswerSheetSplitter


class TestOCRPipeline(unittest.TestCase):
    def setUp(self):
        # 离线模式，避免联网；Windows 建议 safe-ocr
        self.splitter = AnswerSheetSplitter(
            api_key="LOCAL",
            expected_columns=None,
            base_url=None,
            model=None,
            ocr_backend="safe-ocr",
        )
        # 示例图片位于仓库根目录（tests 目录的父级）
        repo_root = Path(__file__).resolve().parents[1]
        self.sample_image = repo_root / "exam.jpg"

    def test_stage0_ocr_items_not_empty(self):
        """运行阶段 0 预处理，断言 OCR 文本不为空。"""
        self.assertTrue(
            self.sample_image.exists(),
            msg=f"示例图片不存在：{self.sample_image}",
        )

        preprocessed = self.splitter.stage0_preprocess(str(self.sample_image))

        ocr_count = len(preprocessed.get("ocr_items", []) or [])
        img_meta = preprocessed.get("image_meta", {})
        self.assertGreater(
            ocr_count,
            0,
            msg=f"OCR 无结果（count={ocr_count}），图像尺寸: {img_meta.get('width')}x{img_meta.get('height')}",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)