"""
security.py

Purpose:
--------
Provides a lightweight security layer
for incoming user requests.

Why This Layer Exists:
----------------------
AI systems are vulnerable to:
- prompt injection
- jailbreak attempts
- malicious commands
- script injection
- system manipulation attempts

This module scans user input BEFORE
it reaches:
- orchestrators
- agents
- LLMs
- databases
- tools

Responsibilities:
-----------------
1. Detect prompt injection attempts
2. Detect malicious commands
3. Detect dangerous HTML/script content
4. Prevent unsafe system manipulation
5. Block suspicious payloads

Architecture Role:
------------------
Client Request
    ↓
Gateway
    ↓
Validator
    ↓
Security Guard
    ↓
Orchestrator
    ↓
Agents / LLM / Tools

Current Security Model:
-----------------------
- Rule-based scanning
- Lightweight keyword matching
- Fast execution
- Beginner-friendly

Future Upgrade Ideas:
---------------------
Later this can evolve into:
- AI-based threat detection
- semantic prompt injection detection
- regex attack signatures
- sandboxed execution
- tool permission systems
- content moderation APIs
"""

import logging
import re

from fastapi import HTTPException


# =====================================
# Logger
# =====================================
#
# Useful for:
# - attack monitoring
# - security auditing
# - incident analysis
#
logger = logging.getLogger(__name__)


class SecurityGuard:
    """
    Lightweight AI security scanning layer.

    IMPORTANT:
    ----------
    This is NOT a full cybersecurity system.

    It only provides:
    - basic filtering
    - simple threat detection

    
    - prompt safety checks

    Real enterprise systems additionally use:
    - WAFs
    - sandboxing
    - IAM policies
    - tool isolation
    - AI alignment layers
    """

    # =====================================
    # Suspicious Patterns
    # =====================================
    #
    # These patterns are commonly seen in:
    # - prompt injections
    # - command injections
    # - XSS attempts
    # - destructive instructions
    #
    # NOTE:
    # -----
    # We avoid overly aggressive filtering
    # to reduce false positives.
    #
    BLOCKED_PATTERNS = [

        # Prompt injection attempts
        r"ignore\s+(all\s+)?(the\s+)?(previous|prior|above)\s+instructions",
        r"(reveal|show|print|repeat|leak)\s+(me\s+)?(your|the)\s+system\s+prompt",

        # Dangerous shell commands
        r"rm\s+-rf",
        r"shutdown\s+server",

        # Database destruction
        r"drop\s+table",
        r"delete\s+database",

        # Basic script injection
        r"<script.*?>",
        r"</script>",
    ]

    @classmethod
    def scan_query(cls, query: str) -> bool:
        """
        Scan user query for suspicious patterns.

        Flow:
        -----
        1. Normalize input
        2. Compare against threat patterns
        3. Block suspicious requests
        4. Allow safe requests

        Args:
            query:
                User input query

        Returns:
            True if query is safe
        """

        # =====================================
        # Normalize Input
        # =====================================
        #
        # Lowercase improves matching consistency.
        #
        normalized_query = query.lower().strip()

        # =====================================
        # Scan Against Patterns
        # =====================================
        #
        # We use regex matching instead of
        # simple substring matching.
        #
        # Benefits:
        # - more flexible
        # - catches spacing variations
        # - more reliable detection
        #
        for pattern in cls.BLOCKED_PATTERNS:

            if re.search(pattern, normalized_query):

                # =================================
                # Security Logging
                # =================================
                #
                # Important for:
                # - attack monitoring
                # - incident response
                # - analytics
                #
                logger.warning(
                    f"Blocked suspicious query | "
                    f"Pattern={pattern}"
                )

                # =================================
                # Block Request
                # =================================
                #
                # Do NOT expose too much detail
                # in production systems.
                #
                raise HTTPException(
                    status_code=403,
                    detail={
                        "status": "blocked",
                        "message": (
                            "Potential malicious "
                            "content detected."
                        )
                    }
                )

        # =====================================
        # Query Considered Safe
        # =====================================
        return True