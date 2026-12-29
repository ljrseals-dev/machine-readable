# Integration

## 1. Install FTLC
```bash
./scripts/install_ftlc.sh        # wraps the official: curl -fsSL https://ftlc.sh | bash
ftlc --version
```
Use a specific binary with `export FTLC=/path/to/ftlc`.

## 2. Local model via Ollama (no extra packages)
```bash
ollama pull qwen2.5-coder:7b
python3 machine_thought_ftlc.py think "exact sum of the first 1000 primes" --model qwen2.5-coder:7b
```
From Python:
```python
from machine_thought_ftlc import think, ollama_generate

r1 = think("exact sum of the first 1000 primes", generate=ollama_generate("qwen2.5-coder:7b"))
print(r1["ok"], r1["stdout"], r1["attempts"])

r2 = think("is that sum prime?", previous_result=r1["stdout"], generate=ollama_generate())
```
`think()` asks the model for a C++ kernel, compiles and runs it, and on a compile or run error sends the JSON result back to the model for up to 2 fixes. `OLLAMA_HOST` is honoured.

## 2b. Alternative: any OpenAI-compatible local server
LM Studio, `llama-server` (llama.cpp), `mlx_lm.server` (Apple silicon) and vLLM all speak `/v1/chat/completions`.
```bash
export OPENAI_BASE_URL=http://127.0.0.1:1234/v1      # LM Studio default; llama-server is usually :8080/v1
python3 machine_thought_ftlc.py think "exact sum of the first 1000 primes" --backend openai --model <loaded-model-name>
```
```python
from machine_thought_ftlc import think, openai_generate
r = think("exact sum of the first 1000 primes", generate=openai_generate("<loaded-model-name>"))
```
`OPENAI_API_KEY` is optional for local servers. `MT_MODEL` sets a default model name for either backend.

## 3. Any other model
`generate` is just `callable(prompt: str, system: str) -> str`:
```python
def generate(prompt, system):
    return my_client.chat(system=system, user=prompt)   # return the model's text
```

## Result shape
Every call returns the same keys:
```json
{"ok": true, "stage": "run", "stdout": "42", "stderr": "", "exit": 0, "error": null,
 "cached": false, "exe": "/Users/you/.machine_thought_cache/thought_ab12...", "diagnostics": [], "truncated": false}
```
`stage` is `policy`, `compile`, `run`, `generate` or `extract` (where it stopped). On compile errors `diagnostics` holds FTLC's JSON diagnostics (one per line from `--diagnostics-format=json`). `think()` adds `source`, `attempts`, `demo`.
