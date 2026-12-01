"""Fully qualified container image names."""

from __future__ import annotations


class ImageName:
    @staticmethod
    def qualify(image: str) -> str:
        """``ns/x:tag`` -> ``docker.io/ns/x:tag``; ``python:3.11`` -> ``docker.io/library/python:3.11``.

        Podman (Fedora, 42 computers) refuses short names without a TTY ("short-name resolution enforced");
        Docker accepts the full name too, so it is always used."""
        first, _, rest = image.partition("/")
        if rest and ("." in first or ":" in first or first == "localhost"):
            return image  # already has a registry
        return f"docker.io/{image}" if rest else f"docker.io/library/{image}"
