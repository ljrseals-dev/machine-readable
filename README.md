# Machine Thought + FTLC

**Executable reasoning steps for local AI agents** (SimmerX / Ollama style) powered by [FTLC](https://ftlc.sh) — the Faster Than Light Compiler from Rysana.

Agents should never wait on builds. FTLC compiles short, self-contained C++ “thought kernels” directly to a finished static executable in one process (milliseconds), runs them, and feeds the result straight back into the next reasoning step.

Perfect match for fully-local Mac setups (Apple silicon + Intel).

## Quick start

```bash
# Install FTLC (one-time)
./scripts/install_ftlc.sh
# or: curl -fsSL https://ftlc.sh | bash

# Demo (no model needed)
./scripts/run_demo.sh

# With a local Ollama model
python3 machine_thought_ftlc.py think "exact sum of the first 1000 primes" --model qwen2.5-coder:7b

# Or a LM Studio / llama.cpp / mlx-lm server
python3 machine_thought_ftlc.py think "exact sum of the first 1000 primes" --backend openai --model <name>

# Tests (real FTLC if installed, else a g++ shim)
./scripts/run_tests.sh
```

## Repository layout

```
machine-thought-ftlc/
├── machine_thought_ftlc.py   # Core driver + cache
├── pyproject.toml
├── requirements.txt
├── LICENSE / CHANGELOG.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── SAFETY.md
│   └── INTEGRATION.md
├── prompts/
│   ├── system_prompt.txt
│   └── kernel_request.txt
├── examples/                 # Ready-to-compile thought kernels
│   ├── sum_1_to_n.cpp
│   ├── two_sum.cpp
│   ├── fibonacci.cpp
│   ├── prime_check.cpp
│   ├── matrix_multiply.cpp
│   ├── gcd_lcm.cpp
│   ├── sort_and_median.cpp
│   └── checksum.cpp
├── tests/
│   ├── test_compile_and_run.py
│   └── ftlc_shim.py          # g++ stand-in for machine-without-FTLC test runs
├── scripts/
│   ├── install_ftlc.sh
│   ├── run_demo.sh
│   ├── run_tests.sh
│   └── clear_cache.sh
└── src/                      # Future shared helpers
```

## Core idea

1. The model proposes a short, pure C++ `main` (or pure function) that computes something exact.
2. `compile_and_run()` screens the source, compiles it with `ftlc` (cached), runs it with resource limits, and returns structured JSON.
3. The result (or the error, for a retry) is injected into the next prompt. `think()` does this loop for you.

This turns probabilistic text generation into **verifiable, high-performance computation** while staying 100 % local.

## How to wire into a SimmerX / local-agent workflow

See [docs/INTEGRATION.md](docs/INTEGRATION.md) for a full walkthrough.

Short version:

1. Install FTLC once.
2. Tell the model to emit a self-contained C++23 `main` when it needs exact work.
3. Parse the code block → feed to `compile_and_run`.
4. Feed the structured JSON result straight back into the next prompt.

## Safety

See [docs/SAFETY.md](docs/SAFETY.md).

The policy check and limits are **not a sandbox**. Run untrusted model output inside a container or VM.

## License

MIT
