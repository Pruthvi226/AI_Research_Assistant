# GPU and transformer environment audit — 15 December 2026

## Observed environment

| Item | Observation | Evidence / interpretation |
| --- | --- | --- |
| GPU | NVIDIA GeForce RTX 3050 6GB Laptop GPU | `nvidia-smi`; 6,144 MiB dedicated memory. |
| Driver | 610.91; CUDA UMD reports 13.3 | `nvidia-smi`. This is the driver-supported CUDA level, not an installed CUDA Toolkit. |
| CUDA runtime | CuPy 14.2 on runtime 13.02, driver API 13.03 | A fresh CuPy kernel returned `sum([0,1,4,9])=14` on CUDA. Compute capability reported 8.6. |
| CUDA Toolkit | `nvcc` absent; standard Toolkit locations absent | Custom NVRTC/CuPy kernels ran; no full Toolkit was found. |
| PyTorch / Transformers | Both absent from `.venv` | `importlib.util.find_spec` found neither. Pip cache contains no matching Torch/Transformers/NVIDIA wheels. |
| Python | CPython 3.13.7 x64; only 3.13 registered | `py -0p`. Current official Windows PyTorch install page lists Python 3.9–3.12, so this interpreter is outside the documented Windows range. [PyTorch Start Locally](https://docs.pytorch.org/get-started/locally/). |
| RAM | 16.8 GB total; 2.30 GB available at audit | `psutil.virtual_memory()`. |
| Disk | 510.6 GB total; 503,963,648 bytes free at audit | `shutil.disk_usage("C:/")`; only about 0.1% free. |
| Model cache | No Hugging Face cache or `.safetensors`/`.pt`/`.pth` transformer weights found | No model cache in the usual Hugging Face path. Two ignored local quantized ONNX files exist: MiniLM encoder (22,972,370 bytes) and MS MARCO MiniLM cross-encoder (23,143,499 bytes), each with tokenizer/config. They are inference exports, not fine-tuning checkpoints. |
| ONNX CUDA provider | Listed by ORT, but provider initialization fails | Loader reports missing `cublasLt64_13.dll` and requests cuDNN 9 / CUDA 13 dependencies. Session then exposes only `CPUExecutionProvider`; no GPU transformer inference was established in this audit. See system [CUDA EP requirements](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html). |
| Network | Package index unavailable from shell | HTTP(S)/ALL proxy points at `127.0.0.1:9`; pip reports “Ignoring indexes: https://pypi.org/simple” and finds zero locations. No downloads can be relied on from this environment. |
| Kaggle | CLI absent; `~/.kaggle/kaggle.json` absent; no Kaggle environment keys | No authenticated Kaggle GPU session or checkpoint restore is available. |

## Decision for transformer training

Do not attempt to install a multi-gigabyte CUDA framework or model into a volume with about 504 MB free, 2.30 GB currently available RAM, unsupported CPython 3.13 for official Windows PyTorch, and an unreachable package index. No valid PyTorch CUDA training environment can be constructed without additional authorized storage/network or a supported Python runtime. The current session therefore cannot satisfy the mission’s mandatory transformer forward/loss/backward/optimizer-update checks. This is an external environment blocker, not a completed training experiment.

The prior Scientia-EAR CuPy MLP training and gradient report remain valid for their recorded runs, but they are not a substitute for transformer training. No new ranking model was trained in this continuation. The cached ONNX exports may support CPU inference, but CPU-only behavior is not described as GPU inference or fine-tuning.

During later browser verification, the C: volume reached 0 bytes free; it remained full after cleaning the exact generated Playwright traces and Python bytecode caches from this continuation. Subsequent PDF regeneration succeeded by replacing its existing file, but Git commits and larger output creation may fail until space is available. This does not change the measured resource snapshot above; it is an additional current blocker.

## What would unblock the task

Any one of these authorized environment changes is needed before resuming P0 transformer work: (1) a supported Windows Python 3.12 CUDA environment with sufficient writable space and access to PyTorch/cuDNN/model artifacts, (2) an authenticated authorized Kaggle GPU session with sufficient disk, or (3) another approved CUDA training host and checkpoint/data access. This report does not request or perform a purchase, account change, or credential bypass.
