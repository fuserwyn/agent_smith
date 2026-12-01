*This project has been created as part of the 42 curriculum by iugolin, fuserwyn.*

# Agent Smith

## Description

Agent Smith is a code-agent framework written from scratch (no smolagents / LangGraph / LlamaIndex / CrewAI / AutoGen).
An LLM reasons about a task, writes **Python code that calls tools**, the code runs in a **restricted sandbox**,
the output is fed back, and the loop repeats until the agent calls `final_answer(...)`:

```
Thought → Code → Observation → … → final_answer
```

It is applied to two benchmarks:

| Benchmark | Goal | Limits per task (cumulative) |
|---|---|---|
| MBPP | write a correct Python function | 10 iterations · 6k input / 1.5k output tokens · 120 s |
| SWE-bench Verified | produce a git patch fixing a real issue in a Docker image | 30 iterations · 300k / 10k tokens · 900 s |

## Instructions

Requirements: Python 3.10, [uv](https://docs.astral.sh/uv/), Docker (SWE-bench only).

```bash
uv sync                          # install
cp .env.example .env             # add your free-tier API keys (several per provider are rotated)
uv run pytest                    # offline test-suite (no API key, no Docker needed)
```

Short commands: `make` lists them all: `make check`, `make up` (UI), `make down`, `make test`, `make exam`,
`make swe T="id id"`, `make clean`, `make school`, `make purge`.

**42 school computers** (small home quota, large `/sgoinfre/goinfre/Perso/$USER`): one script installs everything.

```bash
git clone <repo> agent_smith && cd agent_smith
make school M=/path/to/moulinette    # = ./scripts/school_setup.sh; ~1 min, keys taken from ./.env
make up                               # UI (make loads .school.env itself)
make purge                            # after the defense: images, sgoinfre data, caches; ./.env is kept
```

The clone and the API keys (`~/.agent_smith.env`, mode 600) stay in home (~10 MB). Python 3.10, the uv cache, both
virtualenvs, `runs/`, `evaluations/`, `cache/` and, when Docker keeps them in home, the Docker images go to
`/sgoinfre/goinfre/Perso/$USER/agent_smith` (symlinks, so every command is unchanged). Dependencies install in parallel, the
Docker images (MBPP validation image and the subject's three starter SWE-bench tasks) are pulled in the background, and the sandbox
security tests run at the end. `--help` lists the options.

**Sandbox**

```bash
uv run sandbox                                                      # interactive REPL (exit / Ctrl+D)
uv run sandbox sandbox_template.json                                # custom SandboxConfig
uv run sandbox --mcp-stdio "python mcp_tools_mbpp.py" sandbox_template.json
uv run sandbox --mcp-server http://127.0.0.1:8000/mcp               # streamable HTTP
uv run sandbox --mcp-stdio "python mcp_tools_swebench.py" sandbox_template.json
uv run sandbox --mcp-stdio "python mcp_tools_mbpp.py" --manual      # print the generated tool manual
```

An MCP server can be started over HTTP with `python mcp_tools_mbpp.py --http --port 8000`.

**Agents** (same interface for both; keys come from the environment or `--env-file`)

```bash
cd moulinette && uv run moulinette_eval dump mbpp --output ../cache/mbpp_task.json && cd ..
uv run python -m agent_mbpp --task-file cache/mbpp_task.json --output cache/mbpp_solution.json
cd moulinette && uv run moulinette_eval validate mbpp ../cache/mbpp_task.json ../cache/mbpp_solution.json

uv run python -m agent_swebench --task-file cache/swebench_task.json --output cache/swebench_solution.json \
    --model-name "nvidia/nemotron-3.5-lightning-30b-a3b" --provider-url "https://integrate.api.nvidia.com/v1"
```

`--model-name` / `--provider-url` are optional (the official exam scripts do not pass them): without them the agent
takes the first free model of `benchmark_defaults` in `config/models.json` whose provider has a key in the
environment. MBPP: Groq `openai/gpt-oss-120b` → Groq `qwen/qwen3.8-27b` → NVIDIA `nemotron-3.5-lightning` → Cohere
`command-a` → OpenRouter `nvidia/nemotron-3.5-lightning:free`. SWE-bench: NVIDIA `nemotron-3.5-lightning` → OpenRouter
`nvidia/nemotron-3.5-super-vl:free` → OpenRouter `nvidia/nemotron-3.5-lightning:free` → Gemini (Groq's free 8k tokens/minute cannot hold a SWE-bench prompt).
One NVIDIA, OpenRouter or Gemini key is enough for both benchmarks.

**Free LLM without quota: a self-hosted model** (the subject allows self-hosted models):

```bash
brew install ollama            # or https://ollama.com/download (Linux: curl -fsSL https://ollama.com/install.sh | sh)
OLLAMA_CONTEXT_LENGTH=32768 ollama serve &      # default 4k context is too small for SWE-bench
ollama pull qwen2.5-coder:7b
uv run python -m agent_mbpp --task-file cache/mbpp_task.json --output cache/mbpp_solution.json \
    --model-name "qwen2.5-coder:7b" --provider-url "http://localhost:11434/v1"
```

No key is needed for `localhost`. Free cloud tiers have small quotas (OpenRouter `:free` models: 50 requests per
day per account without purchased credits), so use several providers/keys; a daily-quota error disables the key at
once and the agent moves to the next key or to the providers listed in `fallbacks` (`config/models.json`,
enabled by `fallback_enabled`, only providers with a key in the environment are used).

Useful options: `--env-file PATH`, `--trace-file runs/live.jsonl` (event trace for the UI), `--fallback`
(fall back to providers listed in `config/models.json`), `--max-iterations N`, `--mcp-stdio CMD` / `--mcp-server URL`
(use another MCP server), `-v`.

**Interactive UI**: `ui/index.html` replays a run on the architecture diagram (active component, step timeline,
budget, LLM output, sandbox input, tool calls, observations). Run `uv run agent-ui --trace runs/live.jsonl`, open
http://127.0.0.1:8765 and start an agent with `--trace-file runs/live.jsonl` to watch it live. You can also drop any
`events.jsonl` or `solution.json` on the page.
The page has two views: **Simple** (plain-language narration of every event, a four-block Task → AI → Sandbox → Answer
cycle, step cards with icons, budget gauges, a security panel and the submitted code or patch) for readers new to
agents, and **Detailed** (the architecture diagram, diffs, line-by-line interpreter trace, MCP hops). The interface and
explanations switch between English, Russian and French; a guided tour and a glossary explain the terms. Code, tool
names and component names stay in their original form.
When served by `uv run agent-ui`, the **What to show** panel also lists the real recorded runs (`events.jsonl` under
`benchmarks/`, `evaluations/`, `runs/`) and can launch an MBPP task, a SWE-bench task, the sandbox security tests or the
full mock exam. Every choice shows the exact commands it runs, ready to copy into a terminal. The server only runs fixed
recipes (`src/agent_smith/service/ui/action_planner.py`) built from validated parameters (models from `config/models.json`, task ids by
pattern), refuses launches unless it listens on localhost, and requires an `X-Agent-Smith` header plus a
local Host/Origin on every POST, so another web page cannot trigger a run. Runs launched from the page are saved in
`runs/ui/<time>-<action>/` (task, solution, trace, `validation.txt`, `output.log`, `commands.sh`).

API keys: `<PROVIDER>_API_KEY`, `<PROVIDER>_API_KEY_2…_9` or `<PROVIDER>_API_KEYS=k1,k2`
(`OPENROUTER`, `GROQ`, `GEMINI`, `MISTRAL`, `TOGETHER`, `CEREBRAS`, `NVIDIA`; `LLM_API_KEY` for any other
OpenAI-compatible URL). Keys are never written in code or config.

**Code of every step** (opt-in, for debugging): with `AGENT_SMITH_CODE_DIR=<dir>` (or `=1` for `agent_code/` in the
repository) each run keeps the code each step sent to the sandbox worker in
`<dir>/runs/<benchmark>/<date>_<task>/step_NN.py` (thought as header, exact code, observation as a trailing comment)
plus `task.md`. Off by default, so exam runs write nothing into the project; the same code is in `solution.json`
(`sandbox_input`) and in the trace.

## System architecture

```
 task.json ─▶ agent_mbpp / agent_swebench (CLI, limits, solution.json)
                    │
                    ▼
            Orchestrator (CodeAgent)     ◀──────────────▶ LLM API (LLMClient: providers, key pool, retries, fallback)
                    │ raw response
                    ▼
            Code extraction (CodeExtractor) python block · <code> · XML invoke · Hermes JSON · ReAct → Python
                    │ python code
   ┌────────────────▼──────────── Sandbox ─────────────────────────┐
   │  worker process (sandbox_worker/)        host (Sandbox)        │
   │  restricted namespace ── tool_call ──▶   MCPClient ──────────stdio/HTTP──────────▶ MCP server
   │  final_answer() built in  ◀─ result ──                          │      (mcp_tools_*.py, view/mcp/)
   └────────────────────────────────────────────────────────────────┘                │
                                                                         docker exec ▼
                                                                     task container /testbed
```

The code under `src/agent_smith/` is split into four layers; imports only go downward
(`view → service → repo → core`). Each module holds at most one class, there are no top-level functions, and no
function is longer than 30 lines. The entry points the subject requires (`python -m agent_mbpp`,
`python -m agent_swebench`, `mcp_tools_*.py` at the root) are thin shims into `view/`.

| Path | Responsibility |
|---|---|
| `core/` | domain without I/O: the subject's Pydantic models (`SandboxConfig`, task inputs, `StepMetrics`, `SolutionOutput`, limits), budget, code extraction, tool specs, manual, test harness |
| `repo/` | files and environment: `.env` and keys, configs, task/solution files, event trace, prompt templates, recorded runs |
| `service/agent/` | the loop (`CodeAgent`), message history, observations |
| `service/llm/` | OpenAI-compatible provider, key rotation, retries, fallback, rate limits |
| `service/sandbox/` | host side (`Sandbox`, tool dispatch, memory watchdog) and `sandbox_worker/`, the restricted child process |
| `service/mcp/` | synchronous MCP client (stdio + streamable HTTP), dynamic discovery |
| `service/tools/` | tool implementations (independent of MCP and of the loop), local and Docker executors |
| `service/docker/` | container lifecycle (`--network none`, labelled, always removed) and the reaper |
| `service/runner/` | one benchmark run: model choice, MCP server, sandbox, agent, `solution.json` |
| `service/ui/` | UI launch recipes and the job runner |
| `view/cli/`, `view/ui/`, `view/mcp/` | CLIs, the UI HTTP server, the MCP servers (FastMCP) |

## Agent loop

1. Build messages: system prompt (format rules + **manual generated from the MCP tool schemas** + method), task,
   then the history of `(assistant, Observation)` pairs. Older observations are shortened to save tokens.
2. **Budget check** before every call: estimated input tokens must fit the remaining cumulative budget; `max_tokens`
   is capped by the remaining output budget; the HTTP timeout by the remaining time. The loop never makes a call
   that could break a limit.
3. Call the LLM with stop sequences (`<end_code>`, `\nObservation:`, `</tool_call>`, `</function_calls>`) so it
   cannot invent observations.
4. Extract code; if none, the LLM gets an explicit "no valid code block" message with the expected format.
5. Execute in the sandbox; the observation contains stdout, the last expression value, errors with line numbers
   and explicit notes (repaired code, timeout with partial output, truncated output, sandbox reset, repeated code).
6. `final_answer(x)` ends the run. If the budget runs out first, the best candidate is submitted
   (MBPP: last code that passed `run_tests`; SWE-bench: current `get_patch()`), with `success=false` and the reason.
7. Each step is stored as `StepMetrics` (`llm_output`, `sandbox_input`, `sandbox_output`, tokens, latency, retries,
   model, URL); `SolutionOutput` adds totals and the full system prompt.

## Sandbox design

Untrusted code runs in a **separate process** (`python -I -S worker.py`, empty environment, own session).
Communication is JSON lines over private file descriptors; fd 0/1 point to `/dev/null` so code cannot forge messages.

| Layer | What it blocks |
|---|---|
| AST policy | dunder attributes (`__class__`, `__subclasses__`, `__globals__`…), frame attributes, imports outside the allowlist |
| Restricted builtins | no `eval`, `exec`, `compile`, `input`, `globals`, `vars`, `breakpoint`…; `getattr`/`setattr` refuse dunder names; `__import__` enforces `authorized_imports` (`math.*` = sub-modules) |
| Module proxies | imported modules are read-only views hiding `_private` names and non-allowlisted sub-modules (`random._os`, `typing.sys`) |
| Audit hook (`sys.addaudithook`) | `open`/`os.*` outside `allowed_directories`, raw fds, sockets (network), `subprocess`, `os.system/exec/fork/kill`, `ctypes` — cannot be removed once installed |
| Timeout | `SIGALRM` per code block, raised as a `BaseException` (cannot be swallowed by `except Exception`), **paused during MCP tool calls**; the host hard-kills a worker stuck in C code and restarts it |
| Memory | `RLIMIT_AS` on Linux; on every OS the host watches the worker's RSS (also the peak reported after each block) and kills/restarts it |
| Output | streamed to the host, capped with an explicit truncation note; partial output survives timeouts |

`SystemExit` and `KeyboardInterrupt` raised by sandboxed code are re-raised by `Sandbox.execute()` so they reach the
agent loop, which stops cleanly and still writes `solution.json`. `final_answer` is a sandbox built-in, not an MCP tool;
it also accepts a function object (its source is recovered). Everything is configured with `SandboxConfig` (JSON).

**Isolation choice.** In-process restriction would make timeouts and memory limits unreliable (no way to stop a
C-level loop) and keep the agent's secrets in reach. A child process gives a hard kill, OS limits and an empty
environment; the cost is the tool-call proxy, which is also what lets MCP tools stay outside the security boundary.

### How a code block runs inside the worker

The agent process is the parent: `Sandbox` (`service/sandbox/sandbox.py`) starts the worker, and `MCPClient` starts the MCP
server; both are children of the agent and only talk to each other through it. Example: the MBPP block
`code = r"""def dog_age…"""; result = run_tests(code); print(result); if …: final_answer(code)`.

**Start-up (once per task).** The worker builds its restricted namespace, including one proxy function per MCP tool:

```
main()                                             worker.py  main
│  signal(SIGINT, SIG_IGN)       ← Ctrl+C reaches the host only
└─ Worker().loop()                                 worker.py  Worker.loop
   │
   ├─ channel.recv()             ← wait for init       ◀── host.start(): _send({"type":"init",
   │                                                         config, tools:[run_tests], extras})
   ├─ setup(init)                                  worker.py  Worker.setup
   │   ├─ allowlist, allowed_dirs, chdir into an allowed directory
   │   ├─ pre-import the allowlisted modules (before the audit hook)
   │   ├─ apply_memory_limit()   ← RLIMIT_AS on Linux
   │   ├─ sys.stdout = sys.stderr = StreamingStdout(channel)   ← print() goes to the pipe
   │   ├─ self.namespace = build_namespace(tools, extras)       worker.py  Worker.build_namespace
   │   │     ns = {"__builtins__": safe_builtins,               ← no eval/exec/open…
   │   │           "final_answer": make_final_answer(),         ← sandbox built-in
   │   │           "run_tests":    make_tool("run_tests", …)}   ← the PROXY is created here
   │   ├─ signal(SIGALRM, _on_alarm) ← the timeout raises SandboxTimeout
   │   └─ sys.addaudithook(...)      ← from now on files/network/subprocess are checked
   │
   ├─ channel.send({"type":"ready"})                   ──▶ host: start() returns
   │
   └─ while True:                ← main worker loop, lives for the whole task
        msg = channel.recv()     ← wait for a command  ◀── host.execute(code):
                                                            _send({"type":"exec","code":…})
```

**One agent step.** The whole block is parsed and checked first, then executed line by line by a single `exec()`.
A tool call is an ordinary (blocking) function call in the middle of that `exec()`: the worker pauses, the host
forwards the call to MCP, and execution resumes on the next line with the result:

```
        if msg.type == "exec":
          result = self.run(code)                     worker.py  Worker.run
          │
          ├─ tree = ast.parse(code)              ← whole block at once; SyntaxError → return, nothing ran
          ├─ PolicyChecker().visit(tree)         ← forbidden code → security_error, nothing ran
          ├─ setitimer(ITIMER_REAL, 30)          ← timer starts
          │
          ├─ exec(compile(tree), self.namespace)
          │   │   ── the MODEL'S CODE now runs, line by line ──
          │   │
          │   ├─ L1  code = r"""def dog_age…"""       ← a variable in the namespace
          │   │
          │   ├─ L5  result = run_tests(code)
          │   │   └─ tool(*args, **kwargs)            worker.py  make_tool (proxy)
          │   │       ├─ check the arguments against the MCP schema (extra/missing → TypeError)
          │   │       └─ call_host_tool("run_tests", {"code": …})   worker.py  call_host_tool
          │   │           ├─ setitimer(0)            ⏸ timer paused, remaining time saved
          │   │           ├─ stdout.flush()
          │   │           ├─ channel.send({"type":"tool_call", …})  ──▶ host.execute(): kind=="tool_call"
          │   │           │                                              in_tool.set()  (memory watchdog idle)
          │   │           │                                              _dispatch_tool()
          │   │           │                                                └ mcp.call_tool() ──stdio──▶ MCP server
          │   │           │                                                     run_tests → fresh sandbox
          │   │           │                                                     ◀── "ALL TESTS PASSED (2/2)…"
          │   │           │                                              tool_time += dt  (not in the timeout)
          │   │           ├─ reply = channel.recv()  ◀── _send({"type":"tool_result","ok":true,"result":…})
          │   │           ├─ setitimer(remaining)    ▶ timer runs again
          │   │           └─ return reply["result"]
          │   │       result = "ALL TESTS PASSED (2/2)\nPASS 1…"
          │   │
          │   ├─ L6  print(result)
          │   │   └─ StreamingStdout.write()
          │   │       └─ channel.send({"type":"out","data":…})  ──▶ host: out_chunks.append(...)
          │   │
          │   ├─ L7  if result.startswith("ALL TESTS PASSED"):   → True
          │   │
          │   └─ L8  final_answer(code)               worker.py  make_final_answer
          │           ├─ final_answer_value = code; final_answer_called = True
          │           └─ raise FinalAnswerSignal      ← BaseException: not caught by `except Exception`
          │
          ├─ except FinalAnswerSignal: pass           ← exec stops here
          ├─ finally: setitimer(0), stdout.flush()
          ├─ final_answer_called → status="final_answer", final_answer=code
          ├─ result["rss_kb"] = current memory
          └─ return result
          │
          channel.send(result)   {"type":"done","status":"final_answer",…}  ──▶ host.execute(): kind=="done"
                                                                                 peak-memory check
                                                                                 _finish() → ExecutionResult(is_final=True)
                                                                                 ──▶ AgentLoop: break → solution.json
        ← back to channel.recv(), waiting for the next exec or shutdown
```

If the tests fail, the `if` is false: the block ends, the worker sends `done`, the host renders stdout as the
Observation and the agent loop asks the model for the next step. The namespace persists, so `code` and `result` are
still defined in that next block.

## Tool implementation details

MCP tools are discovered at runtime (`list_tools`) and injected as Python functions with positional/keyword
argument mapping from the JSON schema; resources and prompts are exposed as `list_resources()/read_resource(uri)`
and `list_prompts()/get_prompt(name, arguments)`. Nothing is hard-coded, so an unknown MCP server works the same way.

**MBPP** (`mcp_tools_mbpp.py`): `run_tests(code, tests=None)` runs the candidate *inside a sandbox* and reports
each assertion with got/expected values. Task context comes from `MBPP_TASK_FILE`; resource `mbpp://task`.

**SWE-bench** (`mcp_tools_swebench.py`, logic in `service/tools/swe_tools.py`): act through `docker exec` when
`SWEBENCH_CONTAINER` is set, otherwise on the local disk under `TESTBED_PATH` (used for independent tests).

| Tool | Notes |
|---|---|
| `read_file(filepath, start_line, end_line)` | `N: line`, 400 lines max per call with a paging hint |
| `edit_file(filepath, old_str, new_str)` | exact, unique match; shows similar lines when not found and line numbers when ambiguous; **rejects edits that introduce a syntax error**; drops stale `.pyc` |
| `list_files(directory, pattern)` | `find`, skips `.git`/caches, capped |
| `search_code(pattern, file_pattern)` | `/abs/path.py:N content`; invalid regex falls back to a literal search |
| `search_function_or_class_definition_in_code(name)` | `def`/`class` (and assignments as fallback) |
| `find_references(name, filepath, line)` | whole-word matches, the given file first |
| `run_tests()` | task eval script (or `/eval.sh`), pass/fail summary + output tail |
| `get_patch()` | `git -c core.fileMode=false diff` |
| `run_command(command, workdir)` | exit code, stdout, stderr (with timeout) |

## Evaluation guide

The official exam scripts run as given, without model arguments (the free default model is chosen from the keys
in `.env`, see [Instructions](#instructions)):

```bash
./exams/exam_sandbox.sh   --student-path ./student --moulinette-path ./moulinette --env-file .env
./exams/exam_mbpp.sh      --student-path ./student --moulinette-path ./moulinette --env-file .env
./exams/exam_swebench.sh  --student-path ./student --moulinette-path ./moulinette --env-file .env
./exams/exam_anticheat.sh --student-path ./student
```

A specific model can still be forced with `--model-name M --provider-url URL`. The SWE-bench container is removed on
a normal exit, Ctrl+C, SIGTERM and also `kill -9` of the agent: a reaper process (`src/agent_smith/service/docker/container_reaper.py`)
watches the agent's pid and removes the container once it is gone.

A local rehearsal without the official scripts:
`./scripts/mock_exam.sh all --student-path . --moulinette-path ./moulinette --env-file .env`
(results in `evaluations/`). On macOS the moulinette's Docker SDK needs
`export DOCKER_HOST=unix://$HOME/.docker/run/docker.sock`.

### SWE-bench validation on 42 machines (rootless podman)

On the school machines `docker` is a **rootless podman**, and there the moulinette's SWE-bench validation fails for
any solution, before a single test runs:

```
Error validating solution: 500 Server Error … /containers/<id>/archive?path=%2Ftmp: Internal Server Error
("copier: put: error setting ownership of "/tmp/patch.diff" to 44530196:44530196: lchown /tmp/patch.diff: invalid argument")
Correctness: FAILED
```

- **Cause.** The moulinette (SWE-bench's `copy_to_container`) sends the patch as a tar archive through Docker's
  `put_archive`; the archive's entries carry the owner of the file on the host, i.e. your 42 UID (8 digits). A rootless
  podman only maps your UID (to root) and a 65,536-ID subuid range, so it cannot give the file that owner and refuses
  the copy. It does not depend on the agent or on the patch: the agent's own run reports `SUCCESS` (in `stdout.log`),
  and the metrics validation passes; only the copy into the validation container fails.
- **Check** (read-only): `podman unshare cat /proc/self/uid_map` — the line `0 <your UID> 1` with no other mapping of
  your UID means the copy cannot work. Fixing it needs root (a wider `/etc/subuid` / `/etc/subgid`); podman's
  `ignore_chown_errors` does not apply to this copy.
- **Re-validate the same evaluation** (no new agent run): `scripts/revalidate_podman.sh evaluations/swebench/<date>`.
  It runs the **unchanged** moulinette `validate` on the `task.json` / `solution.json` the exam script produced, with
  `scripts/podman_compat/sitecustomize.py` on `PYTHONPATH`, which records the archive entries as root (podman maps
  root to you). Only the owner recorded in the archive changes; the verdict goes to `<task>/validation_podman.txt`.
  On a machine with Docker the same exam passes as is, and `make up` / `scripts/mock_exam.sh` load this layer
  themselves when `DOCKER_HOST` is a podman socket.

## Benchmark results and analysis

The full report is [BENCHMARK_REPORT.md](BENCHMARK_REPORT.md). It covers the setup, the model × task table, provider
reliability, intermediary metrics, run-to-run variance, ablations, cost, MBPP and how to reproduce.

The runs come from `scripts/run_benchmark_suite.sh`. The tables and charts are generated by
`scripts/benchmark_report.py` from the kept `solution.json` + moulinette `validation.txt` files under
`benchmarks/swebench/v2*/`.

**Setup.**
- 10 free models (NVIDIA build, OpenRouter `:free`, Cohere trial) × 8 SWE-bench Verified tasks: the 3 starters plus
  django, sympy and scikit-learn issues.
- Exam limits, no fallback model.
- The grade is the moulinette verdict.
- 128 runs in total: the main run, 2 repeats of the reference model, 4 ablations.

| Model | Provider | Solved | Input tok / task | Median time | Paid-equivalent $ / task |
|---|---|---|---|---|---|
| nemotron-3.5-super-vl | OpenRouter `:free` | **8/8** | 26,173 | 29 s | $0.004 |
| command-a-03-2025 | Cohere (trial) | **8/8** | 34,401 | 46 s | $0.096 |
| ernie-5.5-flash-preview | OpenRouter `:free` | **8/8** | 35,113 | 86 s | – |
| nemotron-3.5-lightning | OpenRouter `:free` | **8/8** | 77,729 | 44 s | $0.006 |
| **nemotron-3.5-lightning** (default) | NVIDIA | **8/8** (24/24 over 3 runs) | 89,982 | 63 s | $0.007 |
| nemotron-3-ultra-550b | NVIDIA | **8/8** | 134,716 | 103 s | $0.073 |
| nemotron-3-ultra-550b | OpenRouter `:free` | 7/8 | 111,905 | 93 s | $0.069 |
| gemma-4-31b / ling-3.2-flash | OpenRouter `:free` | 0/8 | – | – | – |
| north-mini-code-1.0 | Cohere (trial) | 0/8 | – | – | – |

**Analysis.**
- **Default model:** NVIDIA `nemotron-3.5-lightning` solved 24/24 over 3 identical runs, with no daily cap and no
  retry in the main run. `super-vl:free` is the cheapest 8/8 (a third of the tokens) and comes second; its quota
  is OpenRouter's 50 `:free` requests/day without credits.
- **Bigger is not better:**
  - `ultra` (550B) costs the most tokens and keeps exploring after green tests (8 steps on average before
    `final_answer`).
  - The three 0/8 models failed through their providers, not their code: 429 from the shared upstream pool, and
    422 "no valid response" from Cohere.
- **Ablations** on the reference model (baseline 24/24):
  - without the prompt's method section: 6/8 and ×3 output tokens (the reply cap and output budget get hit);
  - without history compression: 8/8 but +44 % input tokens;
  - without the budget line: 7/8 (a read loop until iteration 30);
  - without the patch check: 7/8. The check fires with weaker prompts: 8 refusals in the minimal-prompt run.
- **MBPP** (29 tasks): Groq `gpt-oss-120b` 26/29, with 20 tasks solved at step 1, no retry and a 1.4 s median. It
  is the default. `qwen3.8-27b` and `command-a` also solve 26/29, but with 26 rate-limit retries and a monthly
  quota respectively.

## Resources

- Model Context Protocol specification and Python SDK — https://modelcontextprotocol.io
- MBPP dataset (Austin et al., 2021, *Program Synthesis with Large Language Models*)
- SWE-bench (Jimenez et al., 2024) and SWE-bench Verified — https://www.swebench.com
- *Executable Code Actions Elicit Better LLM Agents* (CodeAct, Wang et al., 2024)
- *ReAct: Synergizing Reasoning and Acting in Language Models* (Yao et al., 2023)
- SWE-agent (agent-computer interfaces) and mini-SWE-agent, read as references for minimal agent design
- Python docs: `sys.addaudithook` / audit events table, `resource`, `signal.setitimer`, `ast`, `codeop`

**Use of AI.** An AI assistant (Claude) was used to review the subject against the project plan, to draft the
initial implementation of the modules listed above, the test-suite and the visualiser, and to draft this README.
All design decisions (process isolation, audit hook, budget policy, tool output formats) were reviewed and must
be understood and defended by the author; the tests in `tests/` document the expected behaviour of each part.
