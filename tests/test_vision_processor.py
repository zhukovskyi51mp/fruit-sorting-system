import numpy as np
import pytest
from unittest.mock import patch
from fakes import FakeYOLO, FakeBox

import vision_processor
from config import CONFIDENCE_THRESHOLD, CROP_SIZE


@pytest.fixture
def vs():
    FakeYOLO.instances.clear()
    with patch.object(vision_processor, "YOLO", FakeYOLO):
        v = vision_processor.VisionSystem()
        yield v

def frame():
    return np.full((480, 640, 3), 50, dtype=np.uint8)


def test_v01_fresh_fruit_not_defective(vs):
    vs.detector.boxes = [FakeBox([100, 100, 200, 220], 0.92)]
    vs.classifier.probs = [0.97, 0.03]
    f = frame()
    out, defect, fconf, rconf = vs.analyze_frame(f)
    assert defect is False
    assert fconf == pytest.approx(0.97) and rconf == 0.0
    assert (out[100, 150] == [0, 255, 0]).all()         
    assert (f == 50).all()                                


def test_v02_rotten_fruit_defective_red_box(vs):
    vs.detector.boxes = [FakeBox([100, 100, 200, 220], 0.9)]
    vs.classifier.probs = [0.1, 0.9]
    out, defect, fconf, rconf = vs.analyze_frame(frame())
    assert defect is True and rconf == pytest.approx(0.9)
    assert (out[100, 150] == [0, 0, 255]).all()           


def test_v03_label_case_insensitive(vs):
    vs.classifier.names = {0: "Fresh", 1: "Rotten"}        
    vs.detector.boxes = [FakeBox([10, 10, 90, 90], 0.9)]
    vs.classifier.probs = [0.2, 0.8]
    assert vs.analyze_frame(frame())[1] is True


def test_v04_defect_label_supported(vs):
    vs.classifier.names = {0: "good", 1: "defect"}
    vs.detector.boxes = [FakeBox([10, 10, 90, 90], 0.9)]
    vs.classifier.probs = [0.3, 0.7]
    assert vs.analyze_frame(frame())[1] is True


def test_v05_low_confidence_box_ignored(vs):
    vs.detector.boxes = [FakeBox([10, 10, 90, 90], CONFIDENCE_THRESHOLD - 0.05)]
    out, defect, fconf, rconf = vs.analyze_frame(frame())
    assert vs.classifier.calls == 0
    assert (defect, fconf, rconf) == (False, 0.0, 0.0)


def test_v06_empty_crop_skipped_without_error(vs):
    vs.detector.boxes = [FakeBox([700, 500, 800, 600], 0.9)] 
    out, defect, fconf, rconf = vs.analyze_frame(frame())
    assert vs.classifier.calls == 0 and defect is False


def test_v07_roi_resized_to_crop_size(vs):
    vs.detector.boxes = [FakeBox([100, 100, 300, 180], 0.9)]
    vs.analyze_frame(frame())
    assert vs.classifier.last_input_shape[:2] == (CROP_SIZE[1], CROP_SIZE[0])


def test_v08_two_fruits_one_rotten(vs):
    vs.detector.boxes = [FakeBox([10, 10, 90, 90], 0.9), FakeBox([200, 200, 300, 300], 0.9)]
    vs.classifier.probs_seq = [[0.95, 0.05], [0.2, 0.8]]
    out, defect, fconf, rconf = vs.analyze_frame(frame())
    assert defect is True
    assert fconf == pytest.approx(0.95) and rconf == pytest.approx(0.8)


def test_v09_no_detections(vs):
    out, defect, fconf, rconf = vs.analyze_frame(frame())
    assert (defect, fconf, rconf) == (False, 0.0, 0.0)


def test_v10_model_switch_only_when_paths_change(vs):
    n = len(FakeYOLO.instances)
    vs.load_models_for_fruit(vs.current_det_model, vs.current_cls_model)
    assert len(FakeYOLO.instances) == n                     
    vs.load_models_for_fruit("orange_detect_original.pt", "orange_cls_original.pt")
    assert len(FakeYOLO.instances) == n + 2
    assert vs.detector.path == "orange_detect_original.pt"
    assert vs.classifier.path == "orange_cls_original.pt"


def test_v11_empty_paths_ignored(vs):
    det = vs.detector
    vs.load_models_for_fruit("", None)
    assert vs.detector is det
