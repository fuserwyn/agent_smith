"""The reply format the agent asks for, and its stop sequences."""


class ReplyFormat:
    FORMAT_RULES = """Every reply has exactly this shape:
Thought: <brief reasoning>
```python
<code>
```<end_code>
Then STOP and wait: the code runs in a Python sandbox and you receive "Observation:" with its printed output.
Never write the Observation yourself. Variables persist between steps. Use print() to see results."""
    END_CODE = "<end_code>"
    STOP_SEQUENCES = [END_CODE, "\nObservation:", "</tool_call>", "</function_calls>"]
    NO_CODE_FEEDBACK = (
        "[ERROR] No valid code block was found in your response, so nothing was executed.\n"
        "Respond with a short Thought, then ONE code block in exactly this format:\n"
        "```python\n# your code, e.g.\nresult = some_tool(arg)\nprint(result)\n```<end_code>\n"
        "To finish, call final_answer(...) inside a code block."
    )
