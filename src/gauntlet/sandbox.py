"""Where grader commands run: as a local subprocess, or inside a Docker container.

Native mode is fast and needs nothing installed, but the candidate's code runs
with your user's permissions. It gets CPU-time and file-size limits, its own
process group (so a timeout kills every child, not just the shell), and that's it.

Docker mode runs each grader in a throwaway container:

    --network none        no exfiltration, no downloading a solution
    --read-only           root filesystem is immutable; /tmp is a small tmpfs
    --memory / --cpus     resource caps
    --pids-limit          no fork bombs
    --cap-drop ALL        no extra kernel capabilities
    --user <you>          files written into the candidate stay removable

The candidate is mounted read-write at /work, the task directory read-only at
/task, and every [link] path read-only at /work/<path>.
"""

from __future__ import annotations

import os
import shlex
import shutil
import signal
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

DEFAULT_IMAGES = {
    "pytest": "gauntlet-runner:python",
    "jest": "gauntlet-runner:node",
    "vitest": "gauntlet-runner:node",
}


class SandboxError(RuntimeError):
    """The sandbox can't run (e.g. Docker isn't installed)."""


@dataclass(frozen=True)
class Result:
    exit_code: int | None
    output: str
    duration_s: float
    timed_out: bool

    @property
    def passed(self) -> bool:
        return self.exit_code == 0 and not self.timed_out


@dataclass(frozen=True)
class Sandbox:
    kind: str = "native"
    """'native' or 'docker'."""
    image: str | None = None
    """Docker image; defaults to the task's [sandbox].image, then DEFAULT_IMAGES."""
    memory: str = "1g"
    cpus: str = "1"
    pids: int = 256
    network: bool = False
    cpu_seconds: int = 120
    """Native mode: RLIMIT_CPU for the grader and its children."""
    max_file_mb: int = 256
    """Native mode: RLIMIT_FSIZE, so a candidate can't fill the disk."""

    def check(self) -> None:
        if self.kind == "docker" and shutil.which("docker") is None:
            raise SandboxError("--sandbox docker needs the docker CLI on PATH")
        if self.kind not in ("native", "docker"):
            raise SandboxError(f"unknown sandbox '{self.kind}' (native or docker)")

    @property
    def links_as_mounts(self) -> bool:
        return self.kind == "docker"

    def resolve_image(self, framework: str, task_image: str | None) -> str:
        return self.image or task_image or DEFAULT_IMAGES[framework]

    def docker_argv(
        self, cmd: str, cand: Path, task_root: Path, links: dict[str, Path], image: str, name: str = ""
    ) -> list[str]:
        argv = [
            "docker", "run", "--rm", "--init", *(["--name", name] if name else []),
            "--network", "bridge" if self.network else "none",
            "--read-only", "--tmpfs", "/tmp:rw,size=256m",
            "--memory", self.memory, "--cpus", self.cpus,
            "--pids-limit", str(self.pids),
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "-v", f"{cand}:/work:rw",
            "-v", f"{task_root}:/task:ro",
            "-w", "/work",
            "-e", "GAUNTLET_TASK_ROOT=/task",
            "-e", "HOME=/tmp",
        ]
        if hasattr(os, "getuid"):
            argv += ["--user", f"{os.getuid()}:{os.getgid()}"]
        for rel, src in links.items():
            argv += ["-v", f"{src}:/work/{rel}:ro"]
        return argv + [image, "sh", "-c", cmd.replace("{python}", "python")]

    def run(
        self,
        cmd: str,
        cand: Path,
        task_root: Path,
        timeout: float,
        *,
        links: dict[str, Path] | None = None,
        framework: str = "pytest",
        task_image: str | None = None,
        extra_env: dict[str, str] | None = None,
    ) -> Result:
        links = links or {}
        on_timeout = None
        if self.kind == "docker":
            name = f"gauntlet-{uuid.uuid4().hex[:12]}"
            argv: list[str] | str = self.docker_argv(
                cmd, cand, task_root, links, self.resolve_image(framework, task_image), name
            )
            env = dict(os.environ)
            shell, preexec = False, None
            # Killing the docker client doesn't stop the container; kill it by name.
            on_timeout = lambda: subprocess.run(["docker", "kill", name], capture_output=True)  # noqa: E731
        else:
            argv = cmd.replace("{python}", shlex.quote(sys.executable))
            env = {k: v for k, v in os.environ.items() if not k.startswith(("PYTEST_", "PYTHON", "NODE_OPTIONS"))}
            env["GAUNTLET_TASK_ROOT"] = str(task_root)
            shell, preexec = True, self._limits
        env.update(extra_env or {})
        return _run(argv, cand, env, timeout, shell=shell, preexec=preexec, on_timeout=on_timeout)

    def _limits(self) -> None:  # runs in the child, before exec
        try:
            import resource

            resource.setrlimit(resource.RLIMIT_CPU, (self.cpu_seconds, self.cpu_seconds))
            size = self.max_file_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_FSIZE, (size, size))
        except (ImportError, ValueError, OSError):
            pass


def _run(argv, cwd: Path, env: dict, timeout: float, *, shell: bool, preexec, on_timeout=None) -> Result:
    start = time.monotonic()
    proc = subprocess.Popen(
        argv,
        shell=shell,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        start_new_session=True,  # own process group, so we can kill the whole tree
        preexec_fn=preexec,
    )
    try:
        out, _ = proc.communicate(timeout=timeout)
        return Result(proc.returncode, out or "", time.monotonic() - start, False)
    except subprocess.TimeoutExpired:
        if on_timeout:
            on_timeout()
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            proc.kill()
        out, _ = proc.communicate()
        return Result(None, out or "", time.monotonic() - start, True)
