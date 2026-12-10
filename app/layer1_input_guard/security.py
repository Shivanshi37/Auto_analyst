"""
security.py

Blocks prompt-injection attempts.

The question is matched against a list of regular expressions for
known injection phrasing ("ignore previous instructions" and similar).
A match is rejected with HTTP 403 before the pipeline runs.

This is a pattern filter, not a classifier: a phrasing that is not on
the list gets through.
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

    Production systems additionally use:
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