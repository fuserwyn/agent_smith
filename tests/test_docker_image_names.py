"""Podman (Fedora / 42 computers) refuses short image names without a TTY: we always pass full names."""

from agent_smith.core.docker.image_name import ImageName
from agent_smith.service.docker.docker_env import DockerEnv


def test_short_names_get_docker_hub():
    assert ImageName.qualify("swebench/sweb.eval.x86_64.sympy_1776_sympy-13480:latest") == \
        "docker.io/swebench/sweb.eval.x86_64.sympy_1776_sympy-13480:latest"
    assert ImageName.qualify("python:3.11-slim") == "docker.io/library/python:3.11-slim"


def test_full_names_unchanged():
    for name in ("docker.io/acme/a:b", "ghcr.io/x/y:1", "localhost/x:1", "localhost:5000/x"):
        assert ImageName.qualify(name) == name


def test_docker_env_uses_full_name_and_keeps_platform():
    env = DockerEnv("swebench/sweb.eval.x86_64.django_1776_django-11066:latest", "django__django-11066")
    assert env.image == "docker.io/swebench/sweb.eval.x86_64.django_1776_django-11066:latest"
    assert env.platform == "linux/amd64"
