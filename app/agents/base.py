import logging
from typing import Optional, Any
from app.utils.llm import llm

logger = logging.getLogger(__name__)

class HermesAgent:
    """
    Base Agent class inspired by Hermes Agent Framework.
    Manages state, system prompts, memory, and tool abstraction.
    """
    def __init__(self, name: str, role: str, goal: str, memory_size: int = 10):
        self.name = name
        self.role = role
        self.goal = goal
        self.memory_size = memory_size
        self.memory: list[dict] = []
        
    def _get_system_prompt(self) -> str:
        return f"You are {self.name}, acting as a {self.role}.\nYour goal is: {self.goal}\n\nPerform your task diligently and answer objectively."
        
    def remember(self, role: str, content: str):
        self.memory.append({"role": role, "content": content})
        if len(self.memory) > self.memory_size:
            self.memory = self.memory[-self.memory_size:]
            
    async def run(self, input_text: str, **kwargs) -> str:
        self.remember("user", input_text)
        
        # Build prompt from memory
        context = "\n".join([f"{m['role']}: {m['content']}" for m in self.memory[:-1]])
        prompt = f"Context history:\n{context}\n\nCurrent task: {input_text}\n"
        
        system = self._get_system_prompt()
        if "instructions" in kwargs:
            system += "\nInstructions: " + kwargs["instructions"]
            
        result = await llm.complete(prompt=prompt, system=system)
        self.remember("assistant", result)
        return result
        
    async def run_json(self, input_text: str, **kwargs) -> dict:
        self.remember("user", input_text)
        
        context = "\n".join([f"{m['role']}: {m['content']}" for m in self.memory[:-1]])
        prompt = f"Context history:\n{context}\n\nCurrent task: {input_text}\n"
        
        system = self._get_system_prompt()
        if "instructions" in kwargs:
            system += "\nInstructions: " + kwargs["instructions"]
            
        result = await llm.complete_json(prompt=prompt, system=system)
        self.remember("assistant", str(result))
        return result
