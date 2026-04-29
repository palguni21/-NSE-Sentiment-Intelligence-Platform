"""
crowdwisdom/hermes_core.py
==========================
Lightweight Hermes-inspired agent framework for CrowdWisdomTrading.

Hermes (github.com/nousresearch/hermes-agent) is a CLI coding-agent tool,
not a pip-installable library with a public Python API.  This module
implements the same architectural concepts Hermes exposes:

  • HermesTool / Tool  – wraps a callable with a name, description, and
                         JSON input/output schema (mirrors Hermes tool-calling)
  • HermesAgent / Agent – holds a system_prompt, a registry of tools, a simple
                         in-process memory log, and an `agent.run(task)` entry-
                         point that dispatches to tools by name and records
                         outcomes (mirrors hermes agent.run / agent.remember)
  • @tool decorator    – convenience decorator to register a function as a
                         Tool on an Agent instance

Public API (matches what each agent file imports):
  from crowdwisdom.hermes_core import HermesAgent          # base class
  from crowdwisdom.hermes_core import Agent                # alias
  from crowdwisdom.hermes_core import HermesMemory
"""
import functools
import logging
from typing import Any, Callable, Dict, List, Optional

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Tool definition
# ──────────────────────────────────────────────────────────────────────────────

class HermesTool:
    """A named, documented callable that an agent can dispatch to."""

    def __init__(
        self,
        name: str,
        description: str,
        fn: Callable,
        input_schema: Optional[Dict[str, Any]] = None,
        output_schema: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.name = name
        self.description = description
        self.fn = fn
        self.input_schema = input_schema or {}
        self.output_schema = output_schema or {}

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        logger.debug(f"[HermesTool] calling '{self.name}'")
        return self.fn(*args, **kwargs)


# Alias used by agent files
Tool = HermesTool


# ──────────────────────────────────────────────────────────────────────────────
# Memory (learning-loop store)
# ──────────────────────────────────────────────────────────────────────────────

class HermesMemory:
    """
    Simple in-process memory that persists agent observations for the
    closed-learning loop (mirrors hermes agent.remember / knowledge-base API).
    """

    def __init__(self) -> None:
        self._entries: List[Dict[str, Any]] = []

    def remember(self, key: str, value: Any, helpful: Optional[bool] = None) -> None:
        """Store a memory entry tagged with an optional helpfulness signal."""
        entry = {"key": key, "value": value, "helpful": helpful}
        self._entries.append(entry)
        logger.debug(f"[HermesMemory] remembered '{key}' (helpful={helpful})")

    # Alias matching expected Hermes API surface
    add_to_memory = remember

    def recall(self, key: str) -> List[Dict[str, Any]]:
        """Return all memory entries matching the given key."""
        return [e for e in self._entries if e["key"] == key]

    def all_entries(self) -> List[Dict[str, Any]]:
        return list(self._entries)


# ──────────────────────────────────────────────────────────────────────────────
# Agent
# ──────────────────────────────────────────────────────────────────────────────

class HermesAgent:
    """
    Hermes-style agent.

    Usage
    -----
    agent = Agent(name="DealsAgent", system_prompt="You fetch NSE deals.")

    @agent.tool("fetch_nse_deals", "Fetches NSE bulk deals")
    def fetch_nse_deals() -> list:
        ...

    result = agent.run("fetch bulk deals for today")

    # Learning loop
    agent.remember("question", {"answer": "...", "helpful": True})
    """

    def __init__(self, name: str, system_prompt: str) -> None:
        self.name = name
        self.system_prompt = system_prompt
        self.memory = HermesMemory()
        self._tools: Dict[str, HermesTool] = {}
        logger.info(f"[HermesAgent] '{name}' initialised.")

    # ------------------------------------------------------------------ #
    #  Memory convenience (mirrors hermes agent.remember)                  #
    # ------------------------------------------------------------------ #

    def remember(self, key: str, value: Any, helpful: Optional[bool] = None) -> None:
        """Delegate to self.memory.remember() — the Hermes learning-loop hook."""
        self.memory.remember(key=key, value=value, helpful=helpful)

    # ------------------------------------------------------------------ #
    #  Tool registration                                                   #
    # ------------------------------------------------------------------ #

    def register_tool(
        self,
        name: str,
        description: str,
        fn: Callable,
        input_schema: Optional[Dict[str, Any]] = None,
        output_schema: Optional[Dict[str, Any]] = None,
    ) -> HermesTool:
        """Explicitly register a callable as a named Hermes tool."""
        t = HermesTool(name, description, fn, input_schema, output_schema)
        self._tools[name] = t
        logger.debug(f"[HermesAgent] '{self.name}' registered tool '{name}'")
        return t

    def tool(
        self,
        name: str,
        description: str,
        input_schema: Optional[Dict[str, Any]] = None,
        output_schema: Optional[Dict[str, Any]] = None,
    ) -> Callable:
        """
        Decorator: wrap a function as a HermesTool and register it on this agent.

        Example
        -------
        @agent.tool("fetch_nse_deals", "Fetches NSE bulk and block deals")
        def fetch_nse_deals() -> list:
            ...
        """
        def decorator(fn: Callable) -> Callable:
            self.register_tool(name, description, fn, input_schema, output_schema)
            @functools.wraps(fn)
            def wrapper(*args: Any, **kwargs: Any) -> Any:
                return fn(*args, **kwargs)
            return wrapper
        return decorator

    # ------------------------------------------------------------------ #
    #  Dispatch                                                            #
    # ------------------------------------------------------------------ #

    def call_tool(self, tool_name: str, *args: Any, **kwargs: Any) -> Any:
        """Call a registered tool by name."""
        if tool_name not in self._tools:
            raise KeyError(f"[HermesAgent] '{self.name}' has no tool '{tool_name}'")
        return self._tools[tool_name](*args, **kwargs)

    def run(self, task: str, **kwargs: Any) -> Any:
        """
        Agent entry-point.  Subclasses override `_execute` to implement
        their pipeline; this wrapper logs the task and records it in memory.
        """
        logger.info(f"[HermesAgent] '{self.name}' running task: {task!r}")
        result = self._execute(task, **kwargs)
        self.memory.remember(key=task, value=result)
        return result

    def _execute(self, task: str, **kwargs: Any) -> Any:
        """Override in subclasses to implement the agent's main logic."""
        raise NotImplementedError(
            f"HermesAgent subclass '{type(self).__name__}' must implement _execute()"
        )


# ──────────────────────────────────────────────────────────────────────────────
# Public aliases — these are what the agent files import
# ──────────────────────────────────────────────────────────────────────────────
Agent = HermesAgent          # from crowdwisdom.hermes_core import Agent
