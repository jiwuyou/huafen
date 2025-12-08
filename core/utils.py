#!/usr/bin/env python3
"""
通用工具：日志与 JSON 处理
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path


def setup_logger(output_dir: Path):
    logger_name = f"AnswerSheetSplitter[{str(output_dir)}]"
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.DEBUG)
    for h in list(logger.handlers):
        logger.removeHandler(h)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.INFO)
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    fh = logging.FileHandler(str(output_dir / "pipeline.log"), encoding="utf-8")
    fh.setLevel(logging.DEBUG)
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    return logger


class Checkpointer:
    def __init__(self, output_dir: Path, logger=None):
        self.output_dir = output_dir
        self.logger = logger

    def __call__(self, message: str):
        ts = datetime.now().isoformat(timespec="seconds")
        try:
            with open(self.output_dir / "last_checkpoint.txt", "a", encoding="utf-8") as f:
                f.write(f"{ts} {message}\n")
        except Exception:
            pass
        try:
            with open(self.output_dir / "progress.json", "w", encoding="utf-8") as f:
                json.dump({"timestamp": ts, "message": message}, f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        if self.logger:
            self.logger.debug(f"[checkpoint] {message}")


def extract_json_from_response(text: str) -> dict:
    import re
    try:
        json_match = re.search(r'```json\s*(.*?)\s*```', text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group(1))
        code_match = re.search(r'```\s*(.*?)\s*```', text, re.DOTALL)
        if code_match:
            return json.loads(code_match.group(1))
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find('{')
        end = text.rfind('}')
        if start >= 0 and end > start:
            return json.loads(text[start:end+1])
        raise ValueError(f"无法从响应中提取 JSON:\n{text}")


def to_native(obj):
    import numpy as np
    if isinstance(obj, dict):
        return {to_native(k): to_native(v) for k, v in obj.items()}
    elif isinstance(obj, (list, tuple)):
        return [to_native(v) for v in obj]
    elif isinstance(obj, (np.generic,)):
        return obj.item()
    else:
        return obj