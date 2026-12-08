import numpy as np

class _T:
    def __init__(self, a): self.a = np.asarray(a)
    def cpu(self): return self
    def numpy(self): return self.a

class FakeBox:
    def __init__(self, xyxy, conf):
        self.xyxy = [_T(xyxy)]
        self.conf = [conf]

class FakeDetResult:
    def __init__(self, boxes): self.boxes = boxes

class FakeProbs:
    def __init__(self, p): self.data = _T(p)

class FakeClsResult:
    def __init__(self, p): self.probs = FakeProbs(p)

class FakeYOLO:
    """Імітує YOLO(path): детектор або класифікатор залежно від імені файлу."""
    instances = []
    def __init__(self, path):
        self.path = path
        self.calls = 0
        self.boxes = []
        self.probs = [1.0, 0.0]
        self.names = {0: "fresh", 1: "rotten"}
        self.probs_seq = None
        FakeYOLO.instances.append(self)
    def __call__(self, img, verbose=False):
        self.calls += 1
        self.last_input_shape = img.shape
        if "cls" in self.path or "epoch" in self.path:
            p = self.probs_seq.pop(0) if self.probs_seq else self.probs
            return [FakeClsResult(p)]
        return [FakeDetResult(self.boxes)]
