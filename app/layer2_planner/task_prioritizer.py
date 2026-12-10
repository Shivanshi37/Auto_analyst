"""
task_prioritizer.py

Purpose:
--------
Assigns execution priority to research subtasks.

Why Prioritization Matters:
---------------------------
In multi-agent systems, tasks should NOT
execute randomly.

Correct execution order improves:
- reasoning quality
- workflow efficiency
- dependency handling
- orchestration stability

Example:
--------
BAD ORDER:
1. Generate recommendation
2. Understand topic

GOOD ORDER:
1. Understand topic
2. Research concepts
3. Analyze findings
4. Generate recommendation

Architecture Role:
------------------
Planner
   ↓
Task Prioritizer
   ↓
Orchestrator
   ↓
Agents

Current Strategy:
-----------------
- Rule-based prioritization
- Keyword matching
- Lightweight scheduling

Future Upgrade:
---------------
Later this can evolve into:
- dependency graphs
- DAG scheduling
- dynamic orchestration
- LLM-based planning
- parallel execution engines
"""

from typing import List, Dict


class TaskPrioritizer:
    """
    Handles task prioritization logic.

    Responsibilities:
    -----------------
    - assign priorities
    - sort execution order
    - prepare orchestration flow
    """

    # =====================================
    # Keyword Priority Rules
    # =====================================
    #
    # Lower number = higher priority.
    #
    # Example:
    # Define → should happen early
    # Recommendation → should happen later
    #
    PRIORITY_KEYWORDS = {

        "define": 1,

        "understand": 1,

        "research": 2,

        "collect": 2,

        "analyze": 3,

        "compare": 4,

        "summarize": 5,

        "recommendation": 6
    }

    @classmethod
    def prioritize_tasks(
        cls,
        subtasks: List[Dict]
    ) -> List[Dict]:
        """
        Prioritize structured subtasks.

        Flow:
        -----
        1. Inspect task descriptions
        2. Determine execution priority
        3. Sort tasks logically
        4. Assign execution order

        Args:
            subtasks:
                List of structured task dictionaries

        Returns:
            Ordered task list
        """

        # =====================================
        # Determine Priority
        # =====================================
        def get_priority(task: Dict) -> int:
            """
            Determine priority score.

            Priority Sources:
            -----------------
            1. Existing task priority
            2. Keyword analysis fallback
            """

            # =================================
            # Respect Existing Priority
            # =================================
            #
            # Planner may already define priority.
            #
            existing_priority = task.get("priority")

            if existing_priority is not None:
                return existing_priority

            # =================================
            # Fallback Keyword Analysis
            # =================================
            #
            description = task.get(
                "description",
                ""
            ).lower()

            for keyword, priority in (
                cls.PRIORITY_KEYWORDS.items()
            ):

                if keyword in description:
                    return priority

            # =================================
            # Unknown Task Priority
            # =================================
            #
            # Lowest execution priority.
            #
            return 999

        # =====================================
        # Sort Tasks
        # =====================================
        #
        # Lower priority number executes first.
        #
        sorted_tasks = sorted(
            subtasks,
            key=get_priority
        )

        # =====================================
        # Assign Execution Order
        # =====================================
        #
        # Helpful for orchestrators.
        #
        for index, task in enumerate(
            sorted_tasks,
            start=1
        ):

            task["execution_order"] = index

        # =====================================
        # Return Ordered Tasks
        # =====================================
        return sorted_tasks