# Safety

**This project is not a sandbox.** The measures below reduce accidents from honest model mistakes. They do not stop deliberately hostile code. Run model output inside an OS-level sandbox (container, VM, macOS `sandbox-exec`) if you do not fully trust the model or its inputs.

## What the driver does

| Layer | What it does | What it does not do |
|---|---|---|
| Policy screen (`policy_violations`) | Rejects `system`, `popen`, `fork`, `exec*`, `dlopen`, sockets, file streams, `<filesystem>`, `asm`, `##`, raw strings, `#include "..."`, oversize source. Comments and string literals are ignored. | Cannot catch every evasion (e.g. building function names at run time, other syscalls). |
| Run limits | Temp working dir, minimal environment, no stdin, CPU limit, 1 MiB file-size limit, no core dumps, 2 GiB address space on Linux, own process group killed on timeout, output capped at 64 KB. | No network or filesystem isolation. macOS does not enforce the memory limit. |
| Prompt rules | Tells the model the same restrictions. | A model can ignore them. |

## Recommended hardening for real use

- Run the whole driver in a container or VM with no network.
- On macOS wrap the binary run with `sandbox-exec` and a profile that denies network and file writes.
- Keep `check_policy=True` (the default).
- Treat `previous_result` and any text fed to the model as untrusted.

## Why FTLC helps (a little)

FTLC compiles from source into one static executable and rejects prebuilt `.o`/`.a`/`.so` and `-l` libraries, so a kernel cannot link arbitrary libraries. That limits dependencies, not behaviour.
