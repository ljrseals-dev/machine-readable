# Architecture

```
prompt (+ previous result / error feedback)
   Local LLM  ───────────────►  C++ code block
      ▲                              │ extract_code()
      │                              ▼
      │                        policy_violations()  ── reject → result(stage="policy")
      │                              │
      │                              ▼
      │                      cache lookup (ftlc version + flags + source)
      │                         hit │        │ miss
      │                             │        ▼
      │                             │   ftlc -o tmp --diagnostics-format=json  → atomic rename
      │                             ▼
      └── JSON result  ◄──────  run in temp dir with limits, capped output
```

## Pieces
- `compile_and_run(source, args, optimize, timeout, check_policy)` - the core primitive.
- `think(step, previous, generate, retries)` - model loop with error feedback.
- `ollama_generate(model)` - stdlib HTTP client for a local Ollama.
- Cache: `~/.machine_thought_cache` (or `MACHINE_THOUGHT_CACHE`), newest 200 kernels kept.

## Notes
- FTLC optimizes by default (like -O3); `optimize=False` passes `-O0 -g`.
- Kernels must be single-file, standard library only (FTLC rejects `-l` libs and prebuilt objects).
- See SAFETY.md: the policy screen and limits are not a sandbox.
