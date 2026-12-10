"""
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

logger = logging.getLogger(__name__)


class SecurityGuard:
    """
    Regex filter for known prompt-injection and injection-style phrasing.

    A basic filter only; it does not replace sandboxing or access
    control around the model.
    """

    # Kept deliberately narrow to limit false positives.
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
        Return True if the query matches no blocked pattern.

        Raises HTTP 403 on a match.
        """

        normalized_query = query.lower().strip()

        for pattern in cls.BLOCKED_PATTERNS:
            if re.search(pattern, normalized_query):
                logger.warning(
                    f"Blocked suspicious query | "
                    f"Pattern={pattern}"
                )

                # The response does not say which pattern matched.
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

        return True
