# Changelog

## 0.2.0 - 2026-12-29

- New model backend: `openai_generate()` for any OpenAI-compatible local server (LM Studio, llama.cpp `llama-server`, `mlx_lm.server`, vLLM). Stdlib only.
- `make_generator(backend, model)` and CLI `think --backend ollama|openai --model NAME`.

## 0.1.1 - 2026-12-29

Fixes
- `machine-thought` console script pointed at a `main()` that did not exist; added a CLI (`demo`, `run`, `think`).
- Cache key now includes FTLC version, flags and source (changing `optimize` used to reuse the old binary); binaries are written atomically; cache is pruned to the newest 200.
- Prompt injection: `step_description` / `previous_result` could end a `//` comment and inject code. They are now sanitised.
- Every result has the same keys (compile errors used to omit some, causing KeyError).
- Child process now runs in a temp dir with a minimal env, CPU/file-size/core limits (plus address-space limit on Linux), its own process group, killed on timeout, output capped at 64 KB.
- Added a textual policy check (blocks system/popen/fork/sockets/file streams/local includes, etc.). It is a screen, not a sandbox.
- Placeholder `think()` replaced by a real model hook: `ollama_generate()`, code-block extraction, and compile-error feedback with retries.
- Compile uses `--diagnostics-format=json`; parsed lines are returned as `diagnostics`.
- `FTLC` and `MACHINE_THOUGHT_CACHE` environment variables; no filesystem work at import time.
- Installer downloads to a temp file and asks before running; `clear_cache.sh` guards against bad paths.
- Tests rewritten (15 cases, run against real FTLC or a g++ shim).

## 0.1.0 – 2026-12-29

- Initial public skeleton
- Core `compile_and_run` + content-addressable cache
- Placeholder `think()` loop ready for Ollama / SimmerX wiring
- Example kernels: sum, two-sum, Fibonacci, primality, matrix multiply, GCD/LCM, median, FNV checksum
- Documentation: architecture, safety, integration
- Prompt templates for agent use
- Smoke tests and helper scripts
