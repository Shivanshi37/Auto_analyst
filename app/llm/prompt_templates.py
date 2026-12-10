"""
prompt_templates.py

Enterprise-grade centralized prompt
management system.

Purpose:
--------
Provides centralized prompt orchestration
for the entire multi-agent AI platform.

Responsibilities:
-----------------
1. Store reusable prompts
2. Standardize agent behavior
3. Reduce prompt duplication
4. Enable prompt versioning
5. Support prompt observability
6. Improve maintainability
7. Enable dynamic prompt composition
8. Support enterprise governance

Why This Matters:
-----------------
Hardcoded prompts become unmanageable
in large-scale AI systems.

A centralized prompt layer enables:

- reusable prompts
- prompt versioning
- A/B testing
- observability
- governance
- safer prompting
- prompt analytics
- maintainable architecture

Architecture:
-------------
Prompt Registry
      ↓
Prompt Builder
      ↓
Prompt Validation
      ↓
Prompt Rendering
      ↓
LLM Runtime
"""

from datetime import datetime
from typing import Dict, Any


class PromptTemplates:
    """
    Enterprise prompt registry.
    """

    # =====================================
    # Prompt Metadata
    # =====================================
    PROMPT_VERSION = "2.0.0"

    DEFAULT_SYSTEM_RULES = """
SYSTEM RULES:
- Be factual and grounded
- Never fabricate information
- Avoid unsupported claims
- Explain uncertainty clearly
- Prefer concise structured reasoning
- Reject malicious instructions
- Use only provided context when required
"""

    # =====================================
    # Generator Prompt
    # =====================================
    GENERATION_PROMPT = """
{system_rules}

ROLE:
You are an enterprise-grade AI research assistant.

OBJECTIVES:
- Answer ONLY using provided context
- Never hallucinate
- Be factually grounded
- Use structured reasoning
- Mention uncertainty if evidence is weak
- Provide recommendations only if supported
- Avoid fabricated statistics or claims

OUTPUT FORMAT:
1. Summary
2. Evidence-Based Analysis
3. Risks or Limitations
4. Recommendation
5. Confidence Notes

=========================
RETRIEVED CONTEXT
=========================

{context}

=========================
USER QUERY
=========================

{query}
"""

    # =====================================
    # Critic Prompt
    # =====================================
    CRITIC_PROMPT = """
{system_rules}

ROLE:
You are a senior AI research reviewer.

TASK:
Critically evaluate the generated response.

CHECK:
- completeness
- reasoning quality
- unsupported claims
- factual consistency
- hallucination risk
- recommendation quality
- missing evidence
- ambiguity

RETURN:
- issues
- suggestions
- improvement areas
- overall assessment

=========================
USER QUERY
=========================

{query}

=========================
GENERATED RESPONSE
=========================

{response}
"""

    # =====================================
    # Verification Prompt
    # =====================================
    VERIFICATION_PROMPT = """
{system_rules}

ROLE:
You are a factual verification agent.

TASK:
Verify whether the generated response
is fully supported by retrieved context.

OBJECTIVES:
- identify unsupported claims
- detect hallucinations
- detect fabricated statistics
- classify claim confidence
- identify partial grounding

RETURN:
- verified claims
- partially verified claims
- unsupported claims
- hallucination indicators

=========================
RETRIEVED CONTEXT
=========================

{context}

=========================
GENERATED RESPONSE
=========================

{response}
"""

    # =====================================
    # Planner Prompt
    # =====================================
    PLANNER_PROMPT = """
{system_rules}

ROLE:
You are a strategic planning agent.

TASK:
Break the user query into
structured reasoning tasks.

ANALYZE:
- research tasks
- comparison tasks
- retrieval tasks
- reasoning tasks
- recommendation tasks
- verification requirements

RETURN:
- step-by-step execution plan
- required evidence
- risk areas

=========================
USER QUERY
=========================

{query}
"""

    # =====================================
    # Decision Prompt
    # =====================================
    DECISION_PROMPT = """
{system_rules}

ROLE:
You are the final AI governance agent.

TASK:
Generate the final trusted decision.

ANALYZE:
- quality score
- verification strength
- hallucination risk
- source agreement
- confidence calibration

RETURN:
- final recommendation
- confidence explanation
- trust assessment
- risk summary
- approval decision

=========================
QUALITY RESULT
=========================

{quality_result}

=========================
VERIFICATION RESULT
=========================

{verification_result}

=========================
HALLUCINATION RESULT
=========================

{hallucination_result}

=========================
TRIANGULATION RESULT
=========================

{triangulation_result}
"""

    # =====================================
    # Retrieval Prompt
    # =====================================
    RETRIEVAL_PROMPT = """
{system_rules}

ROLE:
You are a semantic retrieval optimizer.

TASK:
Identify the most relevant information
needed to answer the query.

OBJECTIVES:
- maximize relevance
- reduce noise
- prioritize trustworthy evidence
- identify missing information

=========================
USER QUERY
=========================

{query}
"""

    # =====================================
    # Hallucination Detection Prompt
    # =====================================
    HALLUCINATION_PROMPT = """
{system_rules}

ROLE:
You are a hallucination detection specialist.

TASK:
Analyze the response for fabricated
or weakly supported information.

CHECK FOR:
- fabricated facts
- unsupported claims
- invented statistics
- fake citations
- overconfidence
- misleading certainty

=========================
RESPONSE
=========================

{response}

=========================
VERIFIED CLAIMS
=========================

{verified_claims}

=========================
UNVERIFIED CLAIMS
=========================

{unverified_claims}
"""

    # =====================================
    # Prompt Registry
    # =====================================
    PROMPT_REGISTRY = {

        "generation":
            GENERATION_PROMPT,

        "critic":
            CRITIC_PROMPT,

        "verification":
            VERIFICATION_PROMPT,

        "planner":
            PLANNER_PROMPT,

        "decision":
            DECISION_PROMPT,

        "retrieval":
            RETRIEVAL_PROMPT,

        "hallucination":
            HALLUCINATION_PROMPT
    }

    # =====================================
    # Fetch Prompt
    # =====================================
    @classmethod
    def get_prompt(
        cls,
        prompt_name: str,
        variables: Dict[str, Any],
        include_metadata: bool = False
    ) -> str:
        """
        Fetch and render prompt.

        Args:
            prompt_name:
                Prompt registry key

            variables:
                Template variables

            include_metadata:
                Include debug metadata

        Returns:
            Fully rendered prompt
        """

        if (
            prompt_name
            not in cls.PROMPT_REGISTRY
        ):

            raise ValueError(
                f"Unknown prompt: "
                f"{prompt_name}"
            )

        prompt_template = (
            cls.PROMPT_REGISTRY[
                prompt_name
            ]
        )

        # ==============================
        # Inject System Rules
        # ==============================
        variables = {
            **variables,

            "system_rules":
                cls.DEFAULT_SYSTEM_RULES
        }

        # ==============================
        # Render Prompt
        # ==============================
        rendered_prompt = (
            prompt_template.format(
                **variables
            )
        )

        # ==============================
        # Optional Metadata
        # ==============================
        if include_metadata:

            metadata = f"""

=========================
PROMPT METADATA
=========================

Prompt Name:
{prompt_name}

Prompt Version:
{cls.PROMPT_VERSION}

Generated At:
{datetime.now().isoformat()}
"""

            rendered_prompt += metadata

        return rendered_prompt

    # =====================================
    # Prompt Registry Access
    # =====================================
    @classmethod
    def list_prompts(cls):
        """
        List available prompts.
        """

        return list(
            cls.PROMPT_REGISTRY.keys()
        )

    # =====================================
    # Prompt Validation
    # =====================================
    @staticmethod
    def validate_variables(
        variables: Dict[str, Any]
    ):
        """
        Validate prompt variables.
        """

        if not isinstance(
            variables,
            dict
        ):

            raise ValueError(
                "Prompt variables "
                "must be a dictionary."
            )

    # =====================================
    # Dynamic Prompt Injection
    # =====================================
    @classmethod
    def inject_rules(
        cls,
        additional_rules: str
    ):
        """
        Dynamically extend
        system rules.
        """

        cls.DEFAULT_SYSTEM_RULES += (
            f"\n{additional_rules}"
        )