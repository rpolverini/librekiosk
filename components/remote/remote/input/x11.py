"""The only place that runs external programs. Argument lists only, never a shell, never user-built commands."""
from __future__ import annotations
import os
import shutil
import subprocess


def _env(settings) -> dict:
    env = os.environ.copy()
    env["DISPLAY"] = settings.display
    if settings.xauthority:
        env["XAUTHORITY"] = settings.xauthority
    return env


def run(settings, args: list[str], data: bytes | None = None, timeout: float = 3.0) -> None:
    if not shutil.which(args[0]):
        raise RuntimeError(f"{args[0]} is not installed")
    try:
        subprocess.run(args, check=True, timeout=timeout, env=_env(settings), input=data,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as e:
        raise RuntimeError(f"{args[0]} failed (is the X session running?)") from e
