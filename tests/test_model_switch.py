import os, sys, time, statistics
import numpy as np
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = {
    "apple": ("bestDetect.pt", "best_50epoch.pt"),
    "orange": ("orange_detect_original.pt", "orange_cls_original.pt"),
}
have_files = all(os.path.exists(os.path.join(ROOT, f)) for p in PAIRS.values() for f in p)
real_yolo = not getattr(sys.modules.get("ultralytics"), "__stub__", False)
pytestmark = pytest.mark.skipif(not (have_files and real_yolo),
                                reason="немає файлів моделей або бібліотеки ultralytics")


def test_m01_switch_models_repeatedly(metrics, monkeypatch):
    monkeypatch.chdir(ROOT)
    import vision_processor
    vs = vision_processor.VisionSystem()
    img = (np.random.rand(480, 640, 3) * 255).astype(np.uint8)
    times = {"apple": [], "orange": []}
    for i in range(10):
        for name in ("orange", "apple"):
            det, cls = PAIRS[name]
            t0 = time.perf_counter()
            vs.load_models_for_fruit(det, cls)
            times[name].append((time.perf_counter() - t0) * 1000)
            assert vs.current_det_model == det and vs.current_cls_model == cls
            out, d, f, r = vs.analyze_frame(img)      # після заміни аналіз працює
            assert out.shape == img.shape
    metrics["model_switch_ms"] = {k: {"mean_ms": round(statistics.mean(v), 1),
                                      "max_ms": round(max(v), 1), "n": len(v)} for k, v in times.items()}
