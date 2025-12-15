#!/usr/bin/env python3
"""
LLM 客户端封装，统一管理 OpenAI 兼容调用与离线模式。
"""

import os
import re
import json
import time
import base64
import mimetypes
from typing import Optional, Dict, Any
from openai import OpenAI


class LLMClient:
    def __init__(self, 
                 api_key: str, 
                 base_url: Optional[str] = None, 
                 model: Optional[str] = None,
                 max_retries: int = 3,
                 timeout: int = 60,
                 temperature: float = 0):
        key_norm = (api_key or "").strip().lower()
        self.offline_mode = key_norm in ("local", "offline", "mock")
        self.client = None if self.offline_mode else (OpenAI(api_key=api_key, base_url=base_url) if base_url else OpenAI(api_key=api_key))
        self.model = model or os.environ.get('MODEL') or 'qwen3-235b-a22b'
        self.max_retries = max_retries
        self.timeout = timeout
        self.temperature = temperature

    def chat(self, prompt: str) -> str:
        """调用LLM，返回原始响应文本"""
        if self.offline_mode:
            raise RuntimeError("离线模式不支持联网聊天调用")
        
        last_error = None
        for attempt in range(self.max_retries):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=self.temperature,
                    timeout=self.timeout,
                )
                return resp.choices[0].message.content
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    # 指数退避
                    wait_time = 2 ** attempt
                    print(f"API调用失败 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                    print(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    raise RuntimeError(f"API调用失败，已重试{self.max_retries}次: {last_error}")
        
        raise RuntimeError(f"API调用失败: {last_error}")
    
    def chat_with_image(self, prompt: str, image_path: Optional[str]) -> str:
        if self.offline_mode:
            raise RuntimeError("离线模式不支持联网聊天调用")
        if not image_path:
            return self.chat(prompt)
        content = []
        content.append({"type": "input_text", "text": prompt})
        try:
            mime, _ = mimetypes.guess_type(image_path)
            if not mime:
                mime = "image/png"
            with open(image_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode("ascii")
            data_url = f"data:{mime};base64,{b64}"
            content.append({"type": "input_image", "image_url": data_url})
        except Exception:
            return self.chat(prompt)
        last_error = None
        for attempt in range(self.max_retries):
            try:
                resp = self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": content}],
                    temperature=self.temperature,
                    timeout=self.timeout,
                )
                return resp.choices[0].message.content
            except Exception as e:
                last_error = e
                if attempt < self.max_retries - 1:
                    wait_time = 2 ** attempt
                    print(f"API调用失败 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                    print(f"等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                else:
                    return self.chat(prompt)
        return self.chat(prompt)
    
    def chat_json(self, prompt: str) -> Dict[Any, Any]:
        """调用LLM并智能提取JSON响应"""
        response_text = self.chat(prompt)
        return self.extract_json(response_text)
    
    @staticmethod
    def extract_json(text: str) -> Dict[Any, Any]:
        """从文本中智能提取JSON
        
        尝试多种策略：
        1. 直接解析整个文本
        2. 提取```json代码块
        3. 查找第一个{到最后一个}
        """
        if not text:
            raise ValueError("响应文本为空")
        
        # 策略1: 直接解析
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # 策略2: 提取```json代码块
        json_block_pattern = r'```json\s*\n(.*?)\n```'
        matches = re.findall(json_block_pattern, text, re.DOTALL | re.IGNORECASE)
        if matches:
            try:
                return json.loads(matches[0])
            except json.JSONDecodeError:
                pass
        
        # 策略3: 提取任意代码块
        code_block_pattern = r'```\s*\n(.*?)\n```'
        matches = re.findall(code_block_pattern, text, re.DOTALL)
        if matches:
            for match in matches:
                try:
                    return json.loads(match)
                except json.JSONDecodeError:
                    continue
        
        # 策略4: 查找第一个{到最后一个}
        first_brace = text.find('{')
        last_brace = text.rfind('}')
        if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
            try:
                json_text = text[first_brace:last_brace + 1]
                return json.loads(json_text)
            except json.JSONDecodeError:
                pass
        
        # 策略5: 查找第一个[到最后一个]（数组格式）
        first_bracket = text.find('[')
        last_bracket = text.rfind(']')
        if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
            try:
                json_text = text[first_bracket:last_bracket + 1]
                return json.loads(json_text)
            except json.JSONDecodeError:
                pass
        
        # 所有策略都失败
        raise ValueError(f"无法从响应中提取有效的JSON。响应内容: {text[:500]}...")
    
    @staticmethod
    def validate_json(data: Dict[Any, Any], required_keys: list = None) -> bool:
        """验证JSON数据的有效性"""
        if not isinstance(data, (dict, list)):
            return False
        
        if required_keys and isinstance(data, dict):
            for key in required_keys:
                if key not in data:
                    return False
        
        return True
