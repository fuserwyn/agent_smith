"""UI server: launch recipes, request guards, recorded traces, job runner."""

import json
import sys
import threading
import time
from http.server import ThreadingHTTPServer

import pytest

from agent_smith.core.benchmark import Benchmark
from agent_smith.core.errors.action_error import ActionError
from agent_smith.repo.models_config_repository import ModelsConfigRepository
from agent_smith.repo.recorded_run_repository import RecordedRunRepository
from agent_smith.service.net.http_transport import HttpTransport
from agent_smith.service.ui.action_planner import ActionPlanner
from agent_smith.service.ui.job_manager import JobManager
from agent_smith.service.ui.job_step import JobStep
from agent_smith.service.ui.model_catalog import ModelCatalog
from agent_smith.view.ui.ui_request_handler import UiRequestHandler

MBPP, SWE_BENCH, ROOT = Benchmark.MBPP, Benchmark.SWE_BENCH, ActionPlanner.ROOT
planner = ActionPlanner()


@pytest.fixture()
def server(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), UiRequestHandler.bound(tmp_path / "live.jsonl"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def call(base, path, body=None, headers=None):
    h = {"Content-Type": "application/json", **({"X-Agent-Smith": "1"} if body is not None else {}), **(headers or {})}
    data = b"" if body is None else json.dumps(body).encode()
    resp = HttpTransport()("GET" if body is None else "POST", base + path, data, h, 10, 10)
    return resp.status_code, resp.text


def test_preview_builds_fixed_commands():
    pv = planner.preview("mbpp", {"task_id": "80"})
    cmds = [s["command"] for s in pv["steps"]]
    assert cmds[0] == ("(cd moulinette && PYTHONPATH=. uv run moulinette_eval dump mbpp --task-id 80 "
                       "--output ../runs/ui/manual-mbpp/task.json)")
    assert "--model-name openai/gpt-oss-120b --provider-url https://api.groq.com/openai/v1" in cmds[1]
    assert cmds[2].startswith("(cd moulinette && PYTHONPATH=. DOCKER_HOST=")  # the moulinette validates in Docker
    assert "uv run moulinette_eval validate mbpp ../runs/ui/manual-mbpp/task.json" in cmds[2]
    assert [s["key"] for s in planner.preview("sandbox", {})["steps"]] == ["step_sandbox"]


@pytest.mark.parametrize("action,params", [
    ("mbpp", {"task_id": "1; rm -rf /"}),
    ("mbpp", {"provider": "groq", "model": "not-in-config"}),
    (SWE_BENCH, {"task_id": "$(id)"}),
    ("bash", {}),
])
def test_invalid_actions_are_rejected(action, params):
    with pytest.raises(ActionError):
        planner.preview(action, params)


def test_trace_paths_are_confined():
    for bad in ("../.env", "benchmarks/../.env", "benchmarks/x/task.json", "/etc/passwd"):
        with pytest.raises(ActionError):
            RecordedRunRepository.safe_trace_path(bad)


def test_post_needs_header_and_local_origin(server):
    assert call(server, "/api/preview", {"action": "sandbox"})[0] == 200
    assert call(server, "/api/preview", {"action": "sandbox"}, {"X-Agent-Smith": "0"})[0] == 403
    assert call(server, "/api/preview", {"action": "sandbox"}, {"Origin": "https://evil.example"})[0] == 403
    assert call(server, "/api/info", None, {"Host": "evil.example"})[0] == 403  # DNS rebinding
    code, body = call(server, "/api/preview", {"action": "mbpp", "params": {"task_id": "x"}})
    assert code == 400 and "number" in body


def test_actions_and_runs_endpoints(server):
    code, body = call(server, "/api/actions")
    data = json.loads(body)
    assert code == 200 and data["defaults"]["mbpp"]["model"] and all("key_ok" in m for m in data["models"])
    assert "OPENROUTER_API_KEY=" not in body  # key presence only, never values
    if (ActionPlanner.MOULINETTE / "moulinette" / "mbpp" / "data" / "sanitized_tasks.json").is_file():  # not in git (CI)
        assert len(data["mbpp"]) > 400 and set(data["mbpp"][0]) == {"id", "split", "text"}  # statements only
    else:
        assert data["mbpp"] == []
    assert '"test_list"' not in body and '"code"' not in body  # never the hidden tests or the reference solution
    code, body = call(server, "/api/trace?path=../.env")
    assert code == 400


def test_job_runs_steps_and_reads_verdict(monkeypatch, tmp_path):
    test_planner = ActionPlanner(jobs_dir=ROOT / "runs" / "ui-test")
    monkeypatch.setattr(test_planner, "plan", lambda action, params, job_dir: [
        JobStep("step_dump", [sys.executable, "-c", "print('dumped')"]),
        JobStep("step_validate", [sys.executable, "-c", "print('Overall: PASSED'); raise SystemExit(1)"]),
    ])
    followed = []
    jobs = JobManager(on_trace=followed.append, planner=test_planner)
    try:
        jobs.start("mbpp", {})
        for _ in range(100):
            if jobs.snapshot()["status"] != "running":
                break
            time.sleep(0.05)
        snap = jobs.snapshot()
        assert snap["status"] == "done" and snap["verdict"] == "PASSED"
        assert [s["status"] for s in snap["steps"]] == ["ok", "failed"]  # failed validation = verdict, not a crash
        assert "dumped" in snap["log"] and followed and followed[0].name == "events.jsonl"
        folder = ROOT / snap["dir"]
        assert "Overall: PASSED" in (folder / "validation.txt").read_text() and "[exit 1]" in (folder / "output.log").read_text()
    finally:
        import shutil
        shutil.rmtree(ROOT / "runs" / "ui-test", ignore_errors=True)


def test_embedded_file_mode_commands_match_the_server_recipes():
    """ui/index.html carries the default commands for file:// mode; they must equal ActionPlanner's recipes."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("embed", ROOT / "scripts" / "embed_ui_commands.py")
    embed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(embed)
    stored = embed.embedded(embed.UI.read_text(encoding="utf-8"))
    assert stored == planner.static_commands(), "run: uv run python scripts/embed_ui_commands.py"
    assert "docker context inspect" in stored[SWE_BENCH]["steps"][-1]["command"]


def test_only_free_models_and_free_fallbacks():
    models = ModelCatalog.choices()
    assert models and not any(m["paid"] for m in models)  # the evaluation requires free tiers only
    cfg = ModelsConfigRepository.load()
    assert cfg.fallback_enabled and not any(f.paid for f in cfg.fallbacks)
    for bench in (MBPP, SWE_BENCH):  # every default exists in the model list
        assert all(any(m["provider"] == d["provider"] and m["model"] == d["model"] for m in models)
                   for d in cfg.benchmark_defaults[bench])


def test_mock_exam_runs_the_free_models():
    assert planner.preview("exam", {})["steps"][0]["command"].startswith("./scripts/mock_exam.sh all")


def test_rootless_podman_gets_root_owned_copies_and_docker_is_untouched(tmp_path):
    """School machines: rootless podman cannot chown the moulinette's copies (lchown … invalid argument)."""
    import os
    import subprocess
    code = ("import io, tarfile\nb = io.BytesIO()\nwith tarfile.open(fileobj=b, mode='w') as t: t.add(r'%s', arcname='p')\n"
            "b.seek(0); print(tarfile.open(fileobj=b).getmembers()[0].uid)") % (tmp_path / "f")
    (tmp_path / "f").write_text("x")
    compat = ActionPlanner.PODMAN_COMPAT["PYTHONPATH"]
    uid = {}
    for name, host in (("podman", "unix:///run/user/1/podman/podman.sock"), ("docker", "unix:///var/run/docker.sock")):
        out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                             env={**os.environ, "DOCKER_HOST": host, "PYTHONPATH": compat})
        uid[name] = int(out.stdout.strip())
    assert uid["podman"] == 0 and uid["docker"] == os.getuid()
    for action, params in ((MBPP, {"task_id": "11"}), (SWE_BENCH, {"task_id": "sympy__sympy-14711"})):
        validate = next(s for s in planner.plan(action, params, ROOT / "runs" / "ui" / "x") if s.key == "step_validate")
        assert validate.quiet_env == ActionPlanner.PODMAN_COMPAT and "podman_compat" not in validate.display()
