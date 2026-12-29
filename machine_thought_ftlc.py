#!/usr/bin/env python3
"""machine_thought_ftlc.py - executable "thought kernels" for local AI agents, compiled with FTLC.

    python machine_thought_ftlc.py                      # demo (no model needed)
    python machine_thought_ftlc.py run kernel.cpp       # compile + run a file
    python machine_thought_ftlc.py think "sum 1..100" --model qwen2.5-coder:7b   # needs Ollama
    python machine_thought_ftlc.py think "sum 1..100" --backend openai --model my-model  # LM Studio / llama.cpp / mlx-lm

Environment:
    FTLC                    compiler to use (default: ftlc)
    MACHINE_THOUGHT_CACHE   cache directory (default: ~/.machine_thought_cache)
    OLLAMA_HOST             Ollama address (default: 127.0.0.1:11434)
    OPENAI_BASE_URL         OpenAI-compatible server (default: http://127.0.0.1:1234/v1)
    OPENAI_API_KEY          key for that server (default: not-needed)
    MT_MODEL                default model name for either backend

IMPORTANT: the policy check and resource limits reduce risk but are NOT a sandbox.
Run untrusted model output inside an OS-level sandbox (container, sandbox-exec, VM).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import urllib.request
from functools import lru_cache
from pathlib import Path
from typing import Callable, Optional

__version__ = "0.2.0"

COMPILE_TIMEOUT = 10.0      # seconds
RUN_TIMEOUT = 5.0           # seconds
MAX_OUTPUT = 64 * 1024      # bytes of stdout / stderr returned to the model
MAX_FILE_WRITE = 1024 * 1024  # RLIMIT_FSIZE for the child (bounds runaway output)
MAX_CACHE_ENTRIES = 200
MAX_SOURCE_BYTES = 200_000

_HERE = Path(__file__).resolve().parent


def _ftlc() -> str:
    return os.environ.get("FTLC", "ftlc")


def _cache_dir() -> Path:
    return Path(os.environ.get("MACHINE_THOUGHT_CACHE", str(Path.home() / ".machine_thought_cache")))


# --------------------------------------------------------------------------- results

def _res(ok: bool, stage: str, **kw) -> dict:
    """Every result has the same keys, so callers never hit a KeyError."""
    d = {"ok": ok, "stage": stage, "stdout": "", "stderr": "", "exit": None, "error": None,
         "cached": False, "exe": None, "diagnostics": [], "truncated": False}
    d.update(kw)
    return d


def _clip(text: Optional[str], limit: int = 2000) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + "...[truncated]"


# --------------------------------------------------------------------------- policy

_STRIP = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', re.S)
_BANNED_WORDS = (
    "system popen fork vfork execl execle execlp execv execve execvp posix_spawn "
    "dlopen dlsym socket fopen freopen ofstream ifstream fstream filesystem unlink syscall ptrace "
    "asm __asm__ __asm __import"
).split()
_BANNED_RE = re.compile(r"\b(" + "|".join(map(re.escape, _BANNED_WORDS)) + r")\b")
_BANNED_INCLUDES = re.compile(r"#\s*include\s*<(sys/socket\.h|netdb\.h|arpa/inet\.h|netinet/[^>]*|dlfcn\.h|unistd\.h)>")


def policy_violations(source: str) -> list[str]:
    """Cheap textual screen. A determined attacker can evade it; it only catches honest mistakes."""
    problems = []
    if len(source.encode()) > MAX_SOURCE_BYTES:
        problems.append("source too large")
    if re.search(r'\bR"', source):
        problems.append("raw string literals are not allowed")
    if "##" in source:
        problems.append("token pasting (##) is not allowed")
    if re.search(r'#\s*include\s*"', source):
        problems.append('#include "..." (local files) is not allowed')
    code = _STRIP.sub(" ", source)
    for m in sorted(set(_BANNED_RE.findall(code))):
        problems.append(f"banned identifier: {m}")
    for m in _BANNED_INCLUDES.findall(source):
        problems.append(f"banned header: <{m}>")
    return problems


# --------------------------------------------------------------------------- compile / run

@lru_cache(maxsize=8)
def _version_of(ftlc: str) -> str:
    try:
        return subprocess.run([ftlc, "--version"], capture_output=True, text=True, timeout=5).stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _cache_key(source: str, flags: list[str]) -> str:
    h = hashlib.sha256()
    for part in (_version_of(_ftlc()), "\0".join(flags), source):
        h.update(part.encode())
        h.update(b"\0")
    return h.hexdigest()[:24]


def _parse_diagnostics(stderr: str) -> list[dict]:
    """With --diagnostics-format=json FTLC prints one JSON object per line on stderr."""
    out = []
    for line in stderr.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                d = json.loads(line)
                if isinstance(d, dict):
                    out.append(d)
            except ValueError:
                pass
    return out


def prune_cache(max_entries: int = MAX_CACHE_ENTRIES) -> None:
    """Keep only the most recently used compiled kernels."""
    cache = _cache_dir()
    exes = sorted((p for p in cache.glob("thought_*") if p.suffix == ""),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    for p in exes[max_entries:]:
        p.unlink(missing_ok=True)
        p.with_suffix(".cpp").unlink(missing_ok=True)


def _compile(source: str, flags: list[str], exe: Path, timeout: float) -> dict:
    cache = exe.parent
    src_file = exe.with_suffix(".cpp")
    tmp_exe = cache / f".tmp_{exe.name}_{os.getpid()}"
    src_file.write_text(source)
    cmd = [_ftlc()] + flags + ["--diagnostics-format=json", "-o", str(tmp_exe), str(src_file)]
    try:
        comp = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError:
        return _res(False, "compile", error=f"compiler not found: {_ftlc()!r} (install FTLC or set FTLC)")
    except subprocess.TimeoutExpired:
        tmp_exe.unlink(missing_ok=True)
        return _res(False, "compile", error=f"compile timeout after {timeout}s")
    if comp.returncode != 0 or not tmp_exe.exists():
        tmp_exe.unlink(missing_ok=True)
        return _res(False, "compile", stdout=_clip(comp.stdout, MAX_OUTPUT), stderr=_clip(comp.stderr, MAX_OUTPUT),
                    exit=comp.returncode, diagnostics=_parse_diagnostics(comp.stderr))
    os.replace(tmp_exe, exe)  # atomic: a half-written binary is never served from cache
    return _res(True, "compile")


def _limits(timeout: float) -> Callable[[], None]:
    def apply() -> None:
        try:
            import resource
            cpu = int(timeout) + 1
            resource.setrlimit(resource.RLIMIT_CPU, (cpu, cpu))
            resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_FILE_WRITE, MAX_FILE_WRITE))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
            if sys.platform.startswith("linux"):  # macOS does not enforce RLIMIT_AS
                resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
        except Exception:
            pass
    return apply


def _run(exe: Path, args: list[str], timeout: float) -> dict:
    with tempfile.TemporaryDirectory(prefix="mt_run_") as wd:
        out_p, err_p = Path(wd) / "stdout", Path(wd) / "stderr"
        timed_out = False
        with open(out_p, "wb") as fo, open(err_p, "wb") as fe:
            kwargs = {"preexec_fn": _limits(timeout)} if os.name == "posix" else {}
            p = subprocess.Popen([str(exe.resolve())] + list(args), stdin=subprocess.DEVNULL, stdout=fo,
                                 stderr=fe, cwd=wd, env={"PATH": "/usr/bin:/bin", "LANG": "C"},
                                 start_new_session=True, **kwargs)
            try:
                rc = p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except Exception:
                    p.kill()
                rc = p.wait()
        with open(out_p, "rb") as f:
            out = f.read(MAX_OUTPUT + 1)
        with open(err_p, "rb") as f:
            err = f.read(MAX_OUTPUT + 1)
    truncated = len(out) > MAX_OUTPUT or len(err) > MAX_OUTPUT
    error = None
    if timed_out:
        error = f"timeout after {timeout}s"
    elif rc < 0:
        try:
            error = f"killed by {signal.Signals(-rc).name}"
        except ValueError:
            error = f"killed by signal {-rc}"
    return _res(rc == 0 and not timed_out, "run", exit=rc, error=error, truncated=truncated,
                stdout=out[:MAX_OUTPUT].decode("utf-8", "replace").strip(),
                stderr=err[:MAX_OUTPUT].decode("utf-8", "replace").strip(), exe=str(exe))


def compile_and_run(source: str, args: Optional[list[str]] = None, optimize: bool = True,
                    timeout: float = RUN_TIMEOUT, check_policy: bool = True) -> dict:
    """Compile `source` with FTLC (cached by compiler version + flags + source), run it, return a dict.

    Keys: ok, stage ('policy'|'compile'|'run'), stdout, stderr, exit, error, cached, exe, diagnostics, truncated.
    """
    if check_policy:
        problems = policy_violations(source)
        if problems:
            return _res(False, "policy", error="; ".join(problems))
    flags = [] if optimize else ["-O0", "-g"]  # FTLC optimizes by default (-O3)
    cache = _cache_dir()
    cache.mkdir(parents=True, exist_ok=True)
    exe = cache / f"thought_{_cache_key(source, flags)}"
    cached = exe.exists() and os.access(exe, os.X_OK)
    if cached:
        os.utime(exe)
    else:
        c = _compile(source, flags, exe, COMPILE_TIMEOUT)
        if not c["ok"]:
            return c
        prune_cache()
    r = _run(exe, args or [], timeout)
    r["cached"] = cached
    return r


# --------------------------------------------------------------------------- kernels & prompts

def make_thought_kernel(description: str, signature: str = "int main()") -> str:
    """A tiny kernel template. A model would replace the body."""
    return f'''// Machine Thought kernel - generated for: {_one_line(description)}
#include <cstdio>
#include <cstdint>
#include <cmath>
#include <algorithm>
#include <vector>
#include <string>

{signature} {{
    // === BEGIN MODEL-GENERATED BODY ===
    int a = 40, b = 2;
    printf("%d\\n", a + b);
    return 0;
    // === END MODEL-GENERATED BODY ===
}}
'''


def _one_line(text: str, limit: int = 120) -> str:
    """Make text safe inside a // comment: no newlines, backslashes or comment terminators."""
    t = re.sub(r"[\r\n\\]+", " ", text or "").replace("*/", "* /")
    return t[:limit]


def demo_kernel(step: str, previous: Optional[str]) -> str:
    return f'''#include <cstdio>
int main() {{
    // Thought: {_one_line(step)}
    // Previous: {_one_line(previous or "none")}
    long long n = 1000000, sum = 0;
    for (long long i = 1; i <= n; ++i) sum += i;
    printf("%lld\\n", sum);
    return 0;
}}
'''


_DEFAULT_SYSTEM = """You are a precise reasoning engine that can both think in language and run exact computation.
When a step needs exact numbers or a deterministic algorithm, emit ONE short self-contained C++23 program.
Rules: int main(); print only the final answer on stdout; standard library only; no network, files,
system()/popen/exec, no #include "local" files; no std::wregex, OpenMP or external libraries.
Wrap the code in a ```cpp fenced block."""

_DEFAULT_REQUEST = """Generate a self-contained C++23 thought kernel for this step.

STEP: {{step_description}}

PREVIOUS RESULT:
{{previous_result}}

Return only the code block."""


def _template(name: str, default: str) -> str:
    p = _HERE / "prompts" / name
    return p.read_text() if p.exists() else default


def render_request(step: str, previous: Optional[str], feedback: Optional[str] = None) -> str:
    text = (_template("kernel_request.txt", _DEFAULT_REQUEST)
            .replace("{{step_description}}", step).replace("{{previous_result}}", _clip(previous) or "none"))
    if feedback:
        text += "\n\nYour previous attempt failed with this result; fix it:\n" + _clip(feedback)
    return text


def system_prompt() -> str:
    return _template("system_prompt.txt", _DEFAULT_SYSTEM)


_FENCE = re.compile(r"```[ \t]*(?:cpp|c\+\+|cc|cxx|c)?[ \t]*\r?\n(.*?)```", re.S | re.I)


def extract_code(text: str) -> Optional[str]:
    """Return the first fenced block that contains main(); else the whole text if it looks like code."""
    blocks = _FENCE.findall(text or "")
    for b in blocks:
        if re.search(r"\bmain\s*\(", b):
            return b.strip()
    if not blocks and re.search(r"\bint\s+main\s*\(", text or ""):
        return text.strip()
    return None


# --------------------------------------------------------------------------- model hook

def ollama_generate(model: str = "qwen2.5-coder:7b", timeout: float = 120.0) -> Callable[[str, str], str]:
    """Return generate(prompt, system) -> text using a local Ollama server (stdlib only)."""
    host = os.environ.get("OLLAMA_HOST", "127.0.0.1:11434")
    base = host if "://" in host else f"http://{host}"

    def generate(prompt: str, system: str) -> str:
        body = json.dumps({"model": model, "stream": False, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(base.rstrip("/") + "/api/chat", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)["message"]["content"]
    return generate


def openai_generate(model: str = "local-model", base_url: Optional[str] = None,
                    api_key: Optional[str] = None, timeout: float = 120.0) -> Callable[[str, str], str]:
    """generate(prompt, system) -> text for any OpenAI-compatible local server
    (LM Studio, llama.cpp `llama-server`, `mlx_lm.server`, vLLM, ...). Stdlib only.

    base_url defaults to $OPENAI_BASE_URL or http://127.0.0.1:1234/v1 (LM Studio's default).
    """
    base = (base_url or os.environ.get("OPENAI_BASE_URL") or "http://127.0.0.1:1234/v1").rstrip("/")
    if not base.startswith(("http://", "https://")):
        raise ValueError("base_url must start with http:// or https://")
    key = api_key or os.environ.get("OPENAI_API_KEY") or "not-needed"

    def generate(prompt: str, system: str) -> str:
        body = json.dumps({"model": model, "temperature": 0, "stream": False, "messages": [
            {"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(base + "/chat/completions", data=body, headers={
            "Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = json.load(r)
        return data["choices"][0]["message"].get("content") or ""
    return generate


BACKENDS = ("ollama", "openai")


def make_generator(backend: str = "ollama", model: Optional[str] = None) -> Callable[[str, str], str]:
    """Pick a model backend by name. model defaults: $MT_MODEL, else a backend-specific default."""
    if backend == "ollama":
        return ollama_generate(model or os.environ.get("MT_MODEL") or "qwen2.5-coder:7b")
    if backend == "openai":
        return openai_generate(model or os.environ.get("MT_MODEL") or "local-model")
    raise ValueError(f"unknown backend {backend!r}; choose one of {', '.join(BACKENDS)}")


def think(step_description: str, previous_result: Optional[str] = None,
          generate: Optional[Callable[[str, str], str]] = None, retries: int = 2, **run_kw) -> dict:
    """One machine-thought step.

    With `generate` (prompt, system -> text) the model writes the kernel and gets compile/run errors
    fed back for up to `retries` fixes. Without it, a fixed demo kernel runs (result has demo=True).
    """
    prev = _clip(previous_result)
    if generate is None:
        src = demo_kernel(step_description, prev)
        r = compile_and_run(src, **run_kw)
        r.update(source=src, attempts=1, demo=True)
        return r
    feedback, last = None, _res(False, "generate", error="no attempt made")
    for attempt in range(1, retries + 2):
        try:
            text = generate(render_request(step_description, prev, feedback), system_prompt())
        except Exception as e:  # network down, model missing, ...
            return _res(False, "generate", error=f"{type(e).__name__}: {e}", attempts=attempt, demo=False)
        src = extract_code(text)
        if src is None:
            last = _res(False, "extract", error="no C++ code block with main() in the reply", attempts=attempt, demo=False)
            feedback = last["error"]
            continue
        last = compile_and_run(src, **run_kw)
        last.update(source=src, attempts=attempt, demo=False)
        if last["ok"]:
            return last
        feedback = json.dumps({k: last[k] for k in ("stage", "stdout", "stderr", "exit", "error", "diagnostics")})
    return last


# --------------------------------------------------------------------------- CLI

def main(argv: Optional[list[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="machine-thought", description=__doc__.split("\n")[1])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("demo", help="run the built-in demo (no model)")
    r = sub.add_parser("run", help="compile and run a C++ file")
    r.add_argument("file")
    t = sub.add_parser("think", help="ask a local model to write and run a kernel")
    t.add_argument("step")
    t.add_argument("--backend", choices=BACKENDS, default="ollama")
    t.add_argument("--model", default=None)
    t.add_argument("--previous", default=None)
    ns = ap.parse_args(argv)

    if ns.cmd == "run":
        result = compile_and_run(Path(ns.file).read_text())
    elif ns.cmd == "think":
        result = think(ns.step, ns.previous, generate=make_generator(ns.backend, ns.model))
    else:
        r1 = think("Compute sum 1..1e6 exactly")
        print(json.dumps(r1, indent=2))
        result = think("Verify previous sum is triangular", r1["stdout"]) if r1["ok"] else r1
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
