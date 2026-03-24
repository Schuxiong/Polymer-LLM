from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Optional

from openai import OpenAI

from polymer_review.config import Settings, get_settings


@dataclass
class ProviderInfo:
    id: str
    label: str
    api_key: str
    base_url: str
    default_model: str
    models: list[str]

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)


class LlmGateway:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()

    def list_providers(self) -> list[ProviderInfo]:
        return [
            ProviderInfo(
                id="openai",
                label="OpenAI",
                api_key=self.settings.openai_api_key,
                base_url=self.settings.openai_base_url,
                default_model=self.settings.openai_model,
                models=self._parse_models(self.settings.openai_models, self.settings.openai_model),
            ),
            ProviderInfo(
                id="deepseek",
                label="DeepSeek",
                api_key=self.settings.deepseek_api_key,
                base_url=self.settings.deepseek_base_url,
                default_model=self.settings.deepseek_model,
                models=self._parse_models(self.settings.deepseek_models, self.settings.deepseek_model),
            ),
            ProviderInfo(
                id="moonshot",
                label="Kimi / Moonshot",
                api_key=self.settings.moonshot_api_key,
                base_url=self.settings.moonshot_base_url,
                default_model=self.settings.moonshot_model,
                models=self._parse_models(self.settings.moonshot_models, self.settings.moonshot_model),
            ),
            ProviderInfo(
                id="doubao",
                label="Doubao / Ark",
                api_key=self.settings.doubao_api_key,
                base_url=self.settings.doubao_base_url,
                default_model=self.settings.doubao_model,
                models=self._parse_models(self.settings.doubao_models, self.settings.doubao_model),
            ),
            ProviderInfo(
                id="qwen",
                label="Qwen / DashScope",
                api_key=self.settings.qwen_api_key,
                base_url=self.settings.qwen_base_url,
                default_model=self.settings.qwen_model,
                models=self._parse_models(self.settings.qwen_models, self.settings.qwen_model),
            ),
        ]

    def resolve_provider(self, provider_id: Optional[str], model_name: Optional[str]) -> tuple[ProviderInfo, str]:
        target_provider_id = provider_id or self.settings.default_llm_provider
        providers = {provider.id: provider for provider in self.list_providers()}
        provider = providers.get(target_provider_id)
        if provider is None:
            raise ValueError(f"Unsupported provider: {target_provider_id}")
        if not provider.enabled:
            raise ValueError(f"Provider '{provider.label}' is not configured on the backend.")
        model = model_name or provider.default_model
        return provider, model

    def chat_text(
        self,
        provider_id: Optional[str],
        model_name: Optional[str],
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
    ) -> str:
        provider, model = self.resolve_provider(provider_id, model_name)
        client = self._make_client(provider)
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=temperature,
        )
        message = response.choices[0].message.content if response.choices else ""
        return message or ""

    def chat_json(
        self,
        provider_id: Optional[str],
        model_name: Optional[str],
        system_prompt: str,
        user_prompt: str,
    ) -> dict:
        text = self.chat_text(
            provider_id=provider_id,
            model_name=model_name,
            system_prompt=f"{system_prompt}\n请只返回 JSON 对象，不要输出额外说明。",
            user_prompt=user_prompt,
        )
        payload = self._extract_json(text)
        return json.loads(payload)

    @staticmethod
    def _parse_models(raw_models: str, fallback_model: str) -> list[str]:
        parsed = [item.strip() for item in raw_models.split(",") if item.strip()]
        return parsed or [fallback_model]

    @staticmethod
    def _extract_json(text: str) -> str:
        stripped = text.strip()
        if stripped.startswith("```"):
            stripped = stripped.strip("`")
            if stripped.startswith("json"):
                stripped = stripped[4:].strip()
        start = stripped.find("{")
        end = stripped.rfind("}")
        if start == -1 or end == -1 or end < start:
            raise ValueError("Model response did not contain a JSON object.")
        return stripped[start : end + 1]

    @staticmethod
    def _make_client(provider: ProviderInfo) -> OpenAI:
        kwargs = {"api_key": provider.api_key}
        if provider.base_url:
            kwargs["base_url"] = provider.base_url
        return OpenAI(**kwargs)
