"""The persistent global namespace sandboxed code runs in."""

from .safe_builtins import SafeBuiltins
from .tool_proxy_factory import ToolProxyFactory


class NamespaceBuilder:
    def __init__(self, worker):
        self.worker = worker

    def build(self, tools, extras):
        ns = {"__builtins__": SafeBuiltins(self.worker.allowlist).build(), "__name__": "__main__", "__doc__": None}
        ns["final_answer"] = self.worker.final.function()
        factory = ToolProxyFactory(self.worker)
        for spec in tools:
            ns[spec["name"]] = factory.make(spec["name"], spec.get("params", []), spec.get("doc", ""))
        if "resources" in extras:
            ns["list_resources"] = factory.make("__list_resources", [], "List MCP resources.")
            ns["read_resource"] = factory.make("__read_resource", [{"name": "uri", "required": True}],
                                               "Read an MCP resource by URI.")
        if "prompts" in extras:
            ns["list_prompts"] = factory.make("__list_prompts", [], "List MCP prompts.")
            ns["get_prompt"] = factory.make("__get_prompt", [{"name": "name", "required": True},
                                                             {"name": "arguments", "required": False}],
                                            "Render an MCP prompt.")
        return ns
