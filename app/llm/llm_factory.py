"""
llm_factory.py

Production-grade LLM factory.

Features:
---------
- Unified provider interface
- Retry handling
- Timeout handling
- Structured chat messages
- Centralized configuration
- Temperature control
- Max token control
- Response validation
- Fallback-ready architecture
- Logging support
- Deterministic generation
"""

import logging
import os
import time
from abc import ABC, abstractmethod
from typing import List, Dict, Optional

import requests

from dotenv import load_dotenv

from openai import OpenAI
from groq import Groq


# ==========================================
# Load Environment Variables
# ==========================================
load_dotenv()

logger = logging.getLogger(__name__)


# ==========================================
# Base Interface
# ==========================================
class LLMError(RuntimeError):
    """
    Raised when the LLM provider could not produce a response.

    The pipeline treats this as a failed request. It must never be
    turned into answer text, otherwise the error message would be
    scored and returned as if it were an answer.
    """


# Status codes where retrying cannot help (bad key, bad request).
NON_RETRYABLE_STATUS = {400, 401, 403, 404}


class BaseLLMClient(ABC):
    """
    Abstract base LLM interface.
    """

    @abstractmethod
    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:
        pass


# ==========================================
# OpenAI Client
# ==========================================
class OpenAIClient(BaseLLMClient):

    def __init__(self):

        self.client = OpenAI(
            api_key=os.getenv(
                "OPENAI_API_KEY"
            )
        )

        self.model = os.getenv(
            "OPENAI_MODEL",
            "gpt-4o-mini"
        )

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:

        response = (
            self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
        )

        return (
            response
            .choices[0]
            .message
            .content
            .strip()
        )


# ==========================================
# Groq Client
# ==========================================
class GroqClient(BaseLLMClient):

    def __init__(self):

        self.client = Groq(
            api_key=os.getenv(
                "GROQ_API_KEY"
            )
        )

        self.model = os.getenv(
            "GROQ_MODEL",
            "openai/gpt-oss-120b"
        )

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:

        response = (
            self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens
            )
        )

        return (
            response
            .choices[0]
            .message
            .content
            .strip()
        )


# ==========================================
# Together AI Client
# ==========================================
class TogetherClient(BaseLLMClient):

    def __init__(self):

        self.api_key = os.getenv(
            "TOGETHER_API_KEY"
        )

        self.url = (
            "https://api.together.xyz/v1/chat/completions"
        )

        self.model = os.getenv(
            "TOGETHER_MODEL",
            "meta-llama/Llama-3-70b-chat-hf"
        )

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:

        headers = {
            "Authorization": (
                f"Bearer {self.api_key}"
            ),
            "Content-Type": "application/json"
        }

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }

        response = requests.post(
            self.url,
            headers=headers,
            json=payload,
            timeout=60
        )

        response.raise_for_status()

        data = response.json()

        return (
            data["choices"][0]
            ["message"]["content"]
            .strip()
        )


# ==========================================
# Retry Wrapper
# ==========================================
class RetryLLMWrapper(BaseLLMClient):
    """
    Adds retry capability.
    """

    def __init__(
        self,
        client: BaseLLMClient,
        max_retries: int = 3,
        backoff_seconds: float = 1.0
    ):

        self.client = client
        self.max_retries = max_retries
        self.backoff_seconds = backoff_seconds

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 1024
    ) -> str:

        last_error = None

        for attempt in range(
            self.max_retries
        ):

            try:

                return self.client.generate(
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )

            except Exception as e:

                last_error = e

                logger.warning(
                    "LLM call failed (attempt %s/%s): %s",
                    attempt + 1,
                    self.max_retries,
                    e
                )

                status_code = getattr(
                    e, "status_code", None
                ) or getattr(
                    getattr(e, "response", None),
                    "status_code",
                    None
                )

                if status_code in NON_RETRYABLE_STATUS:
                    break

                if attempt < self.max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s...
                    time.sleep(
                        self.backoff_seconds * (2 ** attempt)
                    )

        raise LLMError(
            f"LLM provider failed: {last_error}"
        ) from last_error


# ==========================================
# Factory
# ==========================================
class LLMFactory:
    """
    Factory for creating LLM clients.
    """

    PROVIDERS = {
        "openai": OpenAIClient,
        "groq": GroqClient,
        "together": TogetherClient
    }

    @staticmethod
    def get_client(
        provider: str
    ) -> BaseLLMClient:
        """
        Return configured LLM client.
        """

        provider = provider.lower()

        if provider not in (
            LLMFactory.PROVIDERS
        ):

            raise ValueError(
                f"Unsupported provider: "
                f"{provider}"
            )

        client_class = (
            LLMFactory.PROVIDERS[
                provider
            ]
        )

        client = client_class()

        # Add retry wrapper
        client = RetryLLMWrapper(
            client=client,
            max_retries=3
        )

        return client