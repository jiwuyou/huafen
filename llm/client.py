#!/usr/bin/env python3
"""
LLM 客户端封装，统一管理 OpenAI 兼容调用与离线模式。
"""

import os
from typing import Optional
from openai import OpenAI


class LLMClient:
    def __init__(self, api_key: str, base_url: Optional[str] = None, model: Optional[str] = None):
        key_norm = (api_key or "").strip().lower()
        self.offline_mode = key_norm in ("local", "offline", "mock")
        self.client = None if self.offline_mode else (OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key))
        self.model = model or os.environ.get('MODEL') or 'qwen3-235b-a22b'

    def chat(self, prompt: str) -> str:
        if self.offline_mode:
            raise RuntimeError("离线模式不支持联网聊天调用")
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        return resp.choices[0].message.content