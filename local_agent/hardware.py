"""Detect RAM / CPU / GPU and recommend an Ollama model size.

Returns a dict the dashboard and CLI both render. Everything is best-effort;
unknown fields are left out, never guessed.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
from dataclasses import asdict, dataclass
from typing import Optional


@dataclass
class HardwareProfile:
    os: str
    cpu: str
    cpu_cores: int
    ram_gb: float
    gpu_name: Optional[str]
    gpu_vram_gb: Optional[float]

    def to_dict(self) -> dict:
        return asdict(self)


def _total_ram_gb() -> float:
    try:
        import psutil  # type: ignore

        return round(psutil.virtual_memory().total / (1024**3), 1)
    except Exception:
        # Fallback for Windows via WMIC / Linux via /proc.
        if platform.system() == "Windows":
            try:
                out = subprocess.check_output(
                    ["wmic", "ComputerSystem", "get", "TotalPhysicalMemory"],
                    text=True,
                    stderr=subprocess.DEVNULL,
                )
                for line in out.splitlines():
                    line = line.strip()
                    if line.isdigit():
                        return round(int(line) / (1024**3), 1)
            except Exception:
                pass
        elif platform.system() == "Linux":
            try:
                with open("/proc/meminfo") as f:
                    for line in f:
                        if line.startswith("MemTotal:"):
                            kb = int(line.split()[1])
                            return round(kb / (1024**2), 1)
            except Exception:
                pass
    return 0.0


def _cpu_info() -> tuple[str, int]:
    name = platform.processor() or platform.machine() or "unknown"
    cores = os.cpu_count() or 0
    return name, cores


def _gpu_info() -> tuple[Optional[str], Optional[float]]:
    """Best-effort NVIDIA GPU detection via nvidia-smi.

    Returns (name, vram_gb) when a card is found, else (None, None).
    No GPU → the app still works; Ollama will use CPU.
    """

    smi = shutil.which("nvidia-smi")
    if not smi:
        return None, None
    try:
        out = subprocess.check_output(
            [smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            text=True,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        line = out.strip().splitlines()[0]
        name, mem = [x.strip() for x in line.split(",", 1)]
        return name, round(int(mem) / 1024, 1)
    except Exception:
        return None, None


def detect() -> HardwareProfile:
    cpu, cores = _cpu_info()
    gpu_name, vram = _gpu_info()
    return HardwareProfile(
        os=f"{platform.system()} {platform.release()}",
        cpu=cpu,
        cpu_cores=cores,
        ram_gb=_total_ram_gb(),
        gpu_name=gpu_name,
        gpu_vram_gb=vram,
    )


def recommend(profile: HardwareProfile) -> dict:
    """Pick a model and config bucket for this machine.

    - "high": qwen3:8b with full context. Needs ~8GB free RAM or a GPU >=6GB.
    - "standard": qwen3:4b. Fits in ~6GB RAM, runs on CPU.
    - "lite": qwen3:4b with shorter context. Picked only when RAM <6GB.
    """

    ram = profile.ram_gb
    vram = profile.gpu_vram_gb or 0.0

    if vram >= 6 or ram >= 16:
        bucket = "high"
        model = "qwen3:8b"
        num_ctx = 8192
        reason = (
            f"GPU VRAM {vram}GB / RAM {ram}GB — can run the 8B model comfortably."
        )
    elif ram >= 8:
        bucket = "standard"
        model = "qwen3:4b"
        num_ctx = 4096
        reason = f"RAM {ram}GB, no suitable GPU — 4B model on CPU is the safe pick."
    else:
        bucket = "lite"
        model = "qwen3:4b"
        num_ctx = 2048
        reason = (
            f"RAM {ram}GB is tight — 4B model with a smaller context window. "
            "Expect slow responses."
        )

    return {
        "bucket": bucket,
        "model": model,
        "num_ctx": num_ctx,
        "reason": reason,
        "has_gpu": bool(profile.gpu_name),
    }


def report() -> dict:
    p = detect()
    rec = recommend(p)
    return {"profile": p.to_dict(), "recommendation": rec}
