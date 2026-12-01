"""The messages of one LLM request: system prompt, task (and attachments), then the step history."""

from __future__ import annotations

from typing import Any, Dict, List

from agent_smith.core.agent.agent_settings import AgentSettings
from agent_smith.core.agent.observation_text import ObservationText


class MessageBuilder:
    def __init__(self, system_prompt: str, settings: AgentSettings):
        self.system_prompt = system_prompt
        self.settings = settings
        self.history: List[tuple] = []  # (assistant_text, observation_text)
        self.attachments: List[dict] = []

    def window(self) -> int:
        """Index of the first step sent to the model (older ones are summarised by a note)."""
        cap = self.settings.max_history_steps
        return max(0, len(self.history) - cap) if cap else 0

    def build(self, task_prompt: str, compact_all: bool = False) -> List[Dict[str, Any]]:
        msgs: List[Dict[str, Any]] = [{"role": "system", "content": self.system_prompt},
                                      {"role": "user", "content": self._task(task_prompt)}]
        first, n = self.window(), len(self.history)
        for i, (assistant, observation) in enumerate(self.history[first:], start=first):
            recent = (n - i) <= self.settings.keep_recent_steps and not (compact_all and n - i > 1)
            limit = self.settings.observation_max_chars if recent else self.settings.old_observation_chars
            msgs.append({"role": "assistant", "content": assistant})
            msgs.append({"role": "user", "content": "Observation:\n" + ObservationText.truncate(observation, limit)})
        return msgs

    def _task(self, task_prompt: str) -> object:
        first = self.window()
        if first:
            task_prompt += (f"\n\n[{first} earlier step(s) of this run are not shown, to stay within the context "
                            f"window. Their effects are in the project: check its current state instead of assuming.]")
        # attachments (images, audio, video, PDF the user gave): content parts next to the task text.
        # Only in the first steps: an image is thousands of tokens, re-sent with every request otherwise.
        keep = self.settings.attachment_steps
        if self.attachments and keep and len(self.history) >= keep:
            return task_prompt + ("\n\n[The attached file(s) were shown to you in your first steps; they are not "
                                  "repeated, to save context. Rely on what you noted from them.]")
        return [{"type": "text", "text": task_prompt}, *self.attachments] if self.attachments else task_prompt

    def compacted(self, messages: List[Dict[str, Any]]) -> List[int]:
        """Steps whose observation reaches the LLM shortened in this request."""
        sent = [m["content"] for m in messages[2:] if m["role"] == "user"]
        first = self.window()
        return [i + 1 for i, ((_, obs), text) in enumerate(zip(self.history[first:], sent), start=first)
                if text != "Observation:\n" + obs]
