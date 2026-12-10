"""
layer3c_generator.py

Reliable grounded response generator
for Retrieval-Augmented Generation (RAG).

Features:
---------
- Strict grounding
- Hallucination prevention
- Empty context handling
- Deterministic prompting
- Context truncation
- Error handling
- Citation-friendly responses
"""

from typing import Dict, List, Optional

from app.llm.llm_factory import (
    LLMError,
    LLMFactory
)


class Generator:
    """
    Generates grounded AI responses
    using retrieved context only.
    """

    MAX_CONTEXT_CHARS = 12000

    # Conversation history sent to the model.
    MAX_HISTORY_MESSAGES = 6
    MAX_HISTORY_CHARS = 2000

    INSUFFICIENT_CONTEXT_MESSAGE = (
        "I could not find sufficient information "
        "in the retrieved documents."
    )

    def __init__(
        self,
        provider: str = "groq",
        temperature: float = 0.1
    ):
        """
        Initialize LLM provider.

        Args:
            provider:
                LLM provider name

            temperature:
                Lower value = more deterministic
        """

        self.temperature = temperature

        self.llm_client = (
            LLMFactory.get_client(provider)
        )

    def _sanitize_context(
        self,
        context: str
    ) -> str:
        """
        Clean and truncate context.
        """

        if not context:
            return ""

        context = context.strip()

        # Remove excessive whitespace
        context = " ".join(
            context.split()
        )

        # Truncate oversized context
        if len(context) > self.MAX_CONTEXT_CHARS:
            context = context[
                : self.MAX_CONTEXT_CHARS
            ]

        return context

    def _build_prompt(
    self,
    query: str,
    context: str
) -> str:

        return f"""
    You are an expert AI research assistant.

    Your task is to answer the user's question by understanding the retrieved context and explaining it clearly.

    Instructions:
    1. Use ONLY the retrieved context as your source of information.
    2. Do NOT use outside knowledge.
    3. Explain the answer in your own words.
    4. Do NOT copy long sentences or paragraphs from the context.
    5. Summarize and simplify the information while preserving its meaning.
    6. If the answer is not available in the context, reply exactly:
    "I could not find sufficient information in the retrieved documents."
    7. Use bullet points where appropriate.
    8. Keep the answer clear, professional, and easy to understand.

    ========================
    RETRIEVED CONTEXT
    ========================

    {context}

    ========================
    QUESTION
    ========================

    {query}

    ========================
    ANSWER
    ========================

    Generate a professional response using EXACTLY the following structure.

    ## Summary
    - Provide a concise answer in 2–3 sentences.
    - Directly answer the user's question.

    ## Detailed Explanation
    - Explain the concept clearly in your own words.
    - Use only the retrieved context.
    - Do not repeat the summary.
    - Do not copy long sentences from the retrieved documents.

    ## Key Points
    - Present the most important facts as bullet points.
    - Include only information supported by the retrieved context.

    ## Conclusion
    - Summarize the answer in one sentence.

    Rules:
    - Use ONLY the retrieved context as the source of information.
    - Do NOT use outside knowledge.
    - Do NOT invent or assume facts.
    - Do NOT repeat the same information in multiple sections.
    - If the retrieved context does not contain enough information, reply exactly:
    "I could not find sufficient information in the retrieved documents."
    """

    def generate(
        self,
        query: str,
        context: Optional[str],
        history: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """
        Generate a grounded response.

        Args:
            query:
                Current user question
            context:
                Retrieved document context
            history:
                Earlier turns of the conversation as
                {"role": "user" | "assistant", "content": str},
                oldest first. Only the last MAX_HISTORY_MESSAGES
                are sent.

        Raises:
            LLMError: the provider failed. The caller decides what
            to do; the error is never returned as answer text.
        """

        clean_context = self._sanitize_context(context)

        if not clean_context:
            return self.INSUFFICIENT_CONTEXT_MESSAGE

        messages = [
            {
                "role": "system",
                "content": (
                    "You are an expert AI research assistant. "
                    "Read the retrieved context carefully, understand it, "
                    "and answer the user's question in your own words. "
                    "Do not copy long passages from the context. "
                    "Use only the retrieved context as the source of information."
                )
            }
        ]

        # Earlier turns let the model resolve follow-ups such as
        # "explain the second point". Only user/assistant roles are
        # forwarded so a client cannot inject a system message.
        for message in (history or [])[-self.MAX_HISTORY_MESSAGES:]:

            role = message.get("role")
            content = (message.get("content") or "").strip()

            if role in ("user", "assistant") and content:
                messages.append({
                    "role": role,
                    "content": content[:self.MAX_HISTORY_CHARS]
                })

        messages.append({
            "role": "user",
            "content": self._build_prompt(
                query=query,
                context=clean_context
            )
        })

        response = self.llm_client.generate(
            messages=messages,
            temperature=self.temperature
        )

        if not response or not response.strip():
            raise LLMError(
                "LLM provider returned an empty response."
            )

        return response.strip()
