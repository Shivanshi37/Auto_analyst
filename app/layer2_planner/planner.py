"""
planner.py

Decides how a question should be answered before anything is retrieved.

There are two kinds of question, and they need different retrieval:

- A passage question ("how long do refunds take?") is answered by a
  few specific passages. Similarity search finds them.

- A document question ("summarise this paper", "what is in the pdf?")
  is about a whole document. No single passage looks like the question,
  so similarity search returns near-random chunks (often the
  bibliography). These need chunks sampled from across the document.

The plan's `retrieval_strategy` tells the orchestrator which to use.
"""

import re
from typing import Dict


class PlannerAgent:
    """Rule-based query planner. Makes no LLM call."""

    PASSAGE_SEARCH = "passage_search"
    DOCUMENT_OVERVIEW = "document_overview"

    # Words that ask for the whole document rather than a fact in it.
    OVERVIEW_PATTERNS = [
        r"\bsummar(y|ise|ize|ies|ised|ized)\b",
        r"\boverview\b",
        r"\bmain (points?|ideas?|topics?|findings?|contributions?)\b",
        r"\bkey (points?|ideas?|takeaways?|findings?)\b",
        r"\b(tl;?dr|gist)\b",
        r"\bwhat (is|was|are|were) (in|inside) (this|the|that|my)\b",
        r"\bwhat (is|was) (this|the|that|my) "
        r"(paper|pdf|document|doc|file|article|report)\b.*\babout\b",
        r"\bwhat does (this|the|that|my) "
        r"(paper|pdf|document|doc|file|article|report)\b",
        r"\b(explain|describe|tell me about) (this|the|that|my) "
        r"(paper|pdf|document|doc|file|article|report)\b",
    ]

    # "this research paper", "my pdf", "the uploaded document":
    # the question is about one document as a whole.
    DOCUMENT_REFERENCE = (
        r"\b(this|that|my|the (uploaded|attached|given|above)) "
        r"(\w+ )?"
        r"(paper|pdf|document|doc|file|article|report|study)\b"
    )

    # Broad requests that need the whole document when they come
    # with a document reference: "what should I learn from this
    # paper", "important things in my pdf for an interview".
    BROAD_INTENT = (
        r"\b(learn|study|read|revise|prepare|preparing|interview|exam|"
        r"important|focus|understand|know|points?|things|topics?|"
        r"concepts?|questions?|notes|takeaways?|highlights?|"
        r"contributions?|findings?|conclusions?)\b"
    )

    @classmethod
    def generate_plan(cls, query: str) -> Dict:
        """
        Classify the query and choose a retrieval strategy.

        Returns:
            {
                "original_query": str,
                "query_type": "document_overview" | "comparison"
                              | "general_research",
                "retrieval_strategy": "document_overview"
                                      | "passage_search",
                "planning_strategy": "rule_based"
            }
        """

        query_lower = query.lower().strip()

        if any(
            re.search(pattern, query_lower)
            for pattern in cls.OVERVIEW_PATTERNS
        ) or (
            re.search(cls.DOCUMENT_REFERENCE, query_lower)
            and re.search(cls.BROAD_INTENT, query_lower)
        ):
            query_type = cls.DOCUMENT_OVERVIEW
            retrieval_strategy = cls.DOCUMENT_OVERVIEW

        elif " vs " in query_lower or "compare" in query_lower:
            query_type = "comparison"
            retrieval_strategy = cls.PASSAGE_SEARCH

        else:
            query_type = "general_research"
            retrieval_strategy = cls.PASSAGE_SEARCH

        return {
            "original_query": query,
            "query_type": query_type,
            "retrieval_strategy": retrieval_strategy,
            "planning_strategy": "rule_based"
        }
