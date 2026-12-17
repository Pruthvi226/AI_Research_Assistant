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

## Initial decision for pretrained framework fine-tuning

Do not attempt to install a multi-gigabyte CUDA framework or model into a volume with about 504 MB free, 2.30 GB currently available RAM, unsupported CPython 3.13 for the documented Windows PyTorch range at the audit date, and an unreachable package index. A PyTorch fine-tuning environment could not be constructed from those resources. The initial audit therefore did not satisfy the Transformer backward/update gate; the later custom CuPy experiment below did satisfy actual CUDA Transformer training, without satisfying pretrained fine-tuning.

The prior Scientia-EAR CuPy MLP training and gradient report remain valid for their recorded runs. At this audit point, no new ranking model had yet been trained. The user later requested Transformer training within a 20 GiB process cap; a compact CuPy Transformer was trained from random initialization, documented below. The cached ONNX exports remain inference-only and are not fine-tuning weights.

During later browser verification, the C: volume reached 0 bytes free; it remained full after cleaning the exact generated Playwright traces and Python bytecode caches from this continuation. The user subsequently cleared the volume; available disk space later measured about 55.3 GB. This does not change the earlier resource snapshot above.

## What would unblock the task

Any one of these authorized environment changes is needed before resuming P0 transformer work: (1) a supported Windows Python 3.12 CUDA environment with sufficient writable space and access to PyTorch/cuDNN/model artifacts, (2) an authenticated authorized Kaggle GPU session with sufficient disk, or (3) another approved CUDA training host and checkpoint/data access. This report does not request or perform a purchase, account change, or credential bypass.

## User-requested CuPy Transformer training follow-up

A bounded from-scratch Transformer run completed after redirecting CuPy/NVRTC temporary files to a writable local cache and using the elevated local execution context. The 2-layer pre-LN bi-encoder (hidden 128, four heads, FF 384, sequence length 96) trained for five epochs on official NFCorpus train queries and selected its checkpoint on query-disjoint dev queries. It used the cached MiniLM WordPiece tokenizer only; no pretrained weights were used.

The run performed 540 Adam optimizer updates on CUDA in 64.3 seconds. Peak process RSS was 783,618,048 bytes; CuPy reserved 415,228,416 bytes under an explicit 5 GiB pool cap on the 6 GiB RTX 3050. A 20 GiB RSS ceiling was enforced. Nine central finite-difference probes had maximum relative error 0.00150. The saved checkpoint differs from deterministic initialization in all 26 parameter tensors.

The dev result was negative: nDCG@10 0.02290 and Recall@100 0.06577, versus BM25 nDCG@10 0.26816 and Recall@100 0.20277. The paired query-bootstrap interval for nDCG@10 difference was [-0.27692, -0.21446]. The official test qrels were not read. This establishes executable custom CUDA Transformer training within the budget, but not a useful dense retriever, pretrained-model fine-tuning, cross-encoder training, or an independent confirmatory result. Full configuration, hashes, training curve, and reproduction commands are in the model card and experiment report.

## Pretrained fine-tuning availability check

After the user cleared disk space, C: had about 55.2 GB free, so storage was no longer the active blocker. A local, read-only pip dry run still could not resolve PyTorch or Transformers: `PIP_NO_INDEX=1`, and the HTTP(S) proxy is set to the unreachable local endpoint `127.0.0.1:9`. Neither package is installed, and only CPython 3.13 is registered; the official Windows PyTorch installation guide documents Python 3.9–3.12. No cached Hugging Face checkpoint or PyTorch-format trainable weights were found. The only local pretrained model artifacts remain two quantized ONNX inference exports (MiniLM bi-encoder and MS MARCO MiniLM cross-encoder), which do not provide trainable parameters or optimizer state. The read-only resolution check did not alter pip configuration, proxy settings, or install packages.

Thus, GPU from-scratch training under the 20 GiB process cap is complete, but pretrained bi-encoder fine-tuning and cross-encoder training are blocked by the missing supported framework/model artifacts and unavailable package index. Cached models can still be compared as frozen CPU inference baselines; such inference must not be reported as fine-tuning. No official test qrels are needed or opened for the development-only diagnostics. The later diagnostic report records hashes, providers, and measured dev metrics.

The frozen NFCorpus dev comparisons produced nDCG@10 of 0.3036 for full-corpus MiniLM dense retrieval, 0.3099 for BM25+MiniLM RRF with k=10 selected on dev, and 0.2965 for cross-encoder reranking of BM25 top 50; BM25 was 0.2682. These same-dev results are exploratory. MiniLM document encoding took 90.79 seconds and the 16,200 cross-encoder pairs took 398.57 seconds on CPU. The scratch-model diagnostic found 0.9874 mean cosine across random distinct documents and 99.0% corpus-document truncation at 96 WordPieces. See the [frozen-baseline card](model_cards/SCIENTIA_NFCORPUS_FROZEN_BASELINES_V1.md) and [diagnostic report](reports/nfcorpus-transformer-diagnostics-v1.json); test qrels were not read.
