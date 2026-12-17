"""Pinned CPU ONNX helpers for neural retrieval inference."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer


def _preload_cuda_libraries():
    if hasattr(ort, "preload_dlls"):
        ort.preload_dlls(directory="")


class MiniLMEncoder:
    def __init__(self, model_path: Path, tokenizer_path: Path, max_length=256, threads=4, require_cuda=False):
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.enable_truncation(max_length=max_length)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        started = time.perf_counter()
        available = ort.get_available_providers()
        if require_cuda and "CUDAExecutionProvider" not in available:
            raise RuntimeError(f"CUDAExecutionProvider required, available={available}")
        preferred = "CUDAExecutionProvider" if "CUDAExecutionProvider" in available else "CPUExecutionProvider"
        if preferred == "CUDAExecutionProvider":
            _preload_cuda_libraries()
        self.session = ort.InferenceSession(str(model_path), sess_options=options,
                                            providers=[preferred, "CPUExecutionProvider"] if preferred != "CPUExecutionProvider"
                                            else ["CPUExecutionProvider"])
        self.provider = self.session.get_providers()[0]
        self.load_ms = (time.perf_counter() - started) * 1000
        names = {item.name for item in self.session.get_inputs()}
        self.inputs = names
        self.output_name = self.session.get_outputs()[0].name

    def encode_batch(self, texts, batch_size=32):
        output = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            encodings = self.tokenizer.encode_batch(batch)
            inputs = {
                "input_ids": np.asarray([item.ids for item in encodings], dtype=np.int64),
                "attention_mask": np.asarray([item.attention_mask for item in encodings], dtype=np.int64),
            }
            if "token_type_ids" in self.inputs:
                inputs["token_type_ids"] = np.asarray([item.type_ids for item in encodings], dtype=np.int64)
            hidden = self.session.run([self.output_name], inputs)[0]
            mask = inputs["attention_mask"].astype(np.float32)[:, :, None]
            pooled = (hidden * mask).sum(axis=1) / np.maximum(mask.sum(axis=1), 1e-9)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            output.append((pooled / np.maximum(norms, 1e-12)).astype(np.float32))
        return np.concatenate(output, axis=0) if output else np.empty((0, 384), np.float32)


class MiniLMCrossEncoder:
    def __init__(self, model_path: Path, tokenizer_path: Path, max_length=256, threads=4, require_cuda=False):
        self.tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self.tokenizer.enable_truncation(max_length=max_length)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        started = time.perf_counter()
        available = ort.get_available_providers()
        if require_cuda and "CUDAExecutionProvider" not in available:
            raise RuntimeError(f"CUDAExecutionProvider required, available={available}")
        preferred = "CUDAExecutionProvider" if "CUDAExecutionProvider" in available else "CPUExecutionProvider"
        if preferred == "CUDAExecutionProvider":
            _preload_cuda_libraries()
        self.session = ort.InferenceSession(str(model_path), sess_options=options,
                                            providers=[preferred, "CPUExecutionProvider"] if preferred != "CPUExecutionProvider"
                                            else ["CPUExecutionProvider"])
        self.provider = self.session.get_providers()[0]
        self.load_ms = (time.perf_counter() - started) * 1000
        self.inputs = {item.name for item in self.session.get_inputs()}
        self.output_name = self.session.get_outputs()[0].name

    def predict_pairs(self, pairs, batch_size=32):
        scores = []
        for start in range(0, len(pairs), batch_size):
            encodings = self.tokenizer.encode_batch(pairs[start:start + batch_size])
            inputs = {
                "input_ids": np.asarray([item.ids for item in encodings], dtype=np.int64),
                "attention_mask": np.asarray([item.attention_mask for item in encodings], dtype=np.int64),
            }
            if "token_type_ids" in self.inputs:
                inputs["token_type_ids"] = np.asarray([item.type_ids for item in encodings], dtype=np.int64)
            values = self.session.run([self.output_name], inputs)[0].reshape(-1)
            scores.append(values.astype(np.float32))
        return np.concatenate(scores) if scores else np.empty(0, dtype=np.float32)
