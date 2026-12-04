from local_agent import hardware


def test_detect_returns_sensible_fields():
    p = hardware.detect()
    assert p.cpu_cores >= 1
    assert p.ram_gb >= 0  # may be 0 if detection is blocked, but never negative


def test_recommend_buckets():
    high = hardware.recommend(
        hardware.HardwareProfile(os="x", cpu="x", cpu_cores=8, ram_gb=16.0, gpu_name="rtx", gpu_vram_gb=8.0)
    )
    assert high["bucket"] == "high"
    assert high["model"].startswith("qwen3")

    std = hardware.recommend(
        hardware.HardwareProfile(os="x", cpu="x", cpu_cores=8, ram_gb=10.0, gpu_name=None, gpu_vram_gb=None)
    )
    assert std["bucket"] == "standard"
    assert std["model"] == "qwen3:4b"

    lite = hardware.recommend(
        hardware.HardwareProfile(os="x", cpu="x", cpu_cores=4, ram_gb=4.0, gpu_name=None, gpu_vram_gb=None)
    )
    assert lite["bucket"] == "lite"
