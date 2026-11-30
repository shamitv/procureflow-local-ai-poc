# Launching Inkling 2 Mini on a 16 GB laptop GPU

Claude Code ran in a Linux VM during the ProcureFlow build. Its model ran on the Windows laptop across the LAN. This is the laptop’s llama.cpp configuration as of November 29, 2026, for a GeForce RTX 5080 Laptop GPU with 16 GB of VRAM and 64 GB of host RAM.

## Start the Windows service

The reference launcher, `service_Inkling-2-Mini-IQ4_NL.bat`, kept its original filename when the target weights changed to **Inkling-2-Mini-UD-Q4_K_M.gguf**. The batch file’s header also retains an old port. The executable settings select **port 8090**, one slot, and a **200,000-token** context.

Open a Windows Command Prompt in the folder containing the launcher. Set `MODEL_DIR` **inside the batch file** to the folder containing your three GGUF files. The launcher expects `llama-server.exe` and `llama-cli.exe` in its `gpu\llama-b12831` subfolder. Check the prerequisites before launching.

```bat
service_Inkling-2-Mini-IQ4_NL.bat --check
```

The check looks for the server, CLI, and three GGUF files, checks that port 8090 is free, and prints the CLI version. An existing listener makes the check exit early. If the service is already running, `curl.exe http://127.0.0.1:8090/health` checks its health and `curl.exe http://127.0.0.1:8090/v1/models` returns the model ID.

Run `service_Inkling-2-Mini-IQ4_NL.bat` to start with the defaults. The first optional argument sets the port and the second sets the context, so `service_Inkling-2-Mini-IQ4_NL.bat 8093 32768` selects port 8093 and a 32,768-token context. The server binds to `0.0.0.0` so the VM can connect using the laptop’s LAN address. On the default port, an OpenAI-compatible client uses `http://<laptop-LAN-IP>:8090/v1` and model ID `Inkling-2-Mini-UD-Q4_K_M`.

## Effective server command

The launcher uses the **b12831** Windows x64 CUDA 13.5 build. The target and draft use Q8 key/value caches. The first 13 layers’ mixture-of-experts weights stay in system RAM, and the CPU handles the vision projector. The draft model runs on the GPU and proposes up to two tokens at a time.

To run the same configuration directly, open Command Prompt in the folder containing the llama.cpp executables. The command below looks for all three GGUF files in a `models` subfolder. If you keep the weights elsewhere, set `MODEL_DIR` to that folder.

```bat
set "MODEL_DIR=.\models"

".\llama-server.exe" ^
  --model "%MODEL_DIR%\Inkling-2-Mini-UD-Q4_K_M.gguf" ^
  --mmproj "%MODEL_DIR%\mmproj-F16.gguf" --no-mmproj-offload ^
  --parallel 1 --n-cpu-moe 13 --gpu-layers all --fit off --load-mode none ^
  --ctx-size 200000 --cache-type-k q8_0 --cache-type-v q8_0 --cache-prompt ^
  --flash-attn on --ubatch-size 256 --no-op-offload ^
  --model-draft "%MODEL_DIR%\dspark-Inkling-2-Mini-Q8_0.gguf" ^
  --spec-type draft-dspark --spec-draft-n-max 2 --n-gpu-layers-draft all ^
  --cache-type-k-draft q8_0 --cache-type-v-draft q8_0 --spec-draft-n-ubatch 128 ^
  --host 0.0.0.0 --port 8090 --jinja ^
  --reasoning auto --reasoning-effort high --reasoning-format auto --reasoning-budget 12000 ^
  --reasoning-budget-message "Reasoning budget reached. Stop thinking and give the final answer." ^
  --temp 0.6 --top-k 20 --top-p 0.95 --min-p 0.0 ^
  --presence-penalty 0.0 --repeat-penalty 1.08 --repeat-last-n 256 ^
  --alias Inkling-2-Mini-UD-Q4_K_M --verbosity 4
```

## How the settings were chosen

The November 23 IQ4_NL launcher used a 32,768-token context. Archived launchers show the move to UD-Q4_K_M, the addition of a separate DSpark draft model, and the increase to 200,000 tokens. Two comparisons on November 28 guided the coding and memory settings. Both used **b12823**.

| Decision | What the runner measured |
| --- | --- |
| Keep DSpark at two draft tokens, high reasoning effort, and operation offload disabled | On one Python bug, every profile produced a passing patch in all three trials. The median was 12.78 s with these settings, 13.72 s at medium effort, 13.74 s with three-token DFlash2, and 46.05 s with operation offload enabled. These trials used the earlier 12-layer, GPU-vision layout. |
| Keep 13 layers’ expert weights and the vision projector on the CPU | After an 8,192-token text prompt, 12 CPU expert layers with GPU vision left 39 MiB of VRAM free. The 13-layer CPU-vision profile left 779 MiB free and generated 51–52 tokens/s. A 15-layer GPU-vision profile left 1,161 MiB free and generated 44–46 tokens/s. |
| Keep the 200K window with prompt caching | The final 13-layer validation retrieved the target from a fresh 199,950-token prompt and passed a small CPU-vision check. That cold prompt took about 23 minutes to process. Reusing a conversation prefix matters for an agent that sends its history again on each tool call. |

The archived launcher immediately before the switch to b12831 has the same model and inference flags. On November 29, the running service reported build `b12831-169736921`, the UD-Q4_K_M model, and a single **200,192-token** slot for the requested 200,000 context.

## Latest session timings

In the supplied November 29 log, **19 requests** have both a final prompt timing and a final generation timing. The median per-request rate was **154.54 tokens/s** for evaluating prompt tokens and **41.86 tokens/s** for generating output. The observed ranges were 149.15–160.31 and 31.10–46.36 tokens/s respectively.

The last request with complete timings (task `337613`) shows what the wait felt like. Of its 56,447 prompt tokens, llama.cpp restored 50,194 from a checkpoint and evaluated the remaining 6,253 in 41.91 s (149.19 tokens/s). It generated 100 tokens in 2.30 s, at a reported 43.07 tokens/s. Total server time was **44.21 s**, with 65 of 68 proposed draft tokens accepted (95.6%). The log ends during prompt processing for the next request, task `337663`.

## Where to find the tuning records

The tuning records below use paths relative to the root of the `local-llm-runner` checkout used for benchmarking.

- `benchmarks/inkling/2026-11-28-agentic-coding/comparison.md` records the passing-patch trials and prompt-cache behavior.
- `benchmarks/inkling/2026-11-28-vram-feedback/comparison.md` records the placement trials. Its sibling `launcher-validation/` directory contains the subsequent full-context timing, vision response, and validation result.
- `benchmarks/model-comparison/2026-11-28-ornith-vs-inkling/comparison.md` records the host hardware and a separate 120K prompt-processing comparison.
