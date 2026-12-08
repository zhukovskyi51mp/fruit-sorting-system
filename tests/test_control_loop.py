
import numpy as np
import pytest
from unittest.mock import MagicMock, patch

import main
import api_routes
from config import STATUS_FRESH, STATUS_ROTTEN, SORTER_OPEN_TIME

DT = 0.05   
NONE = (False, 0.0, 0.0)


class StopLoop(Exception):
    pass


class FakeConveyor:
    def __init__(self, script):
        self.script = script      
        self.i = -1
        self.sim = MagicMock()
        self.opened, self.closed = [], []
        self.stopped = False
    def t(self):
        return round(self.i * DT, 3)
    def get_camera_frames(self):
        self.i += 1
        if self.i >= len(self.script):
            raise StopLoop()
        return np.zeros((48, 64, 3), np.uint8), np.zeros((48, 64, 3), np.uint8)
    def read_sensor_and_time(self):
        return self.script[self.i].get("sensor", False), self.t()
    def open_sorter(self): self.opened.append(self.t())
    def close_sorter(self): self.closed.append(self.t())
    def stop_simulation(self): self.stopped = True


class FakeVision:
    conv = None
    def __init__(self):
        self.cam = 0
    def load_models_for_fruit(self, d, c): pass
    def analyze_frame(self, frame):
        step = FakeVision.conv.script[FakeVision.conv.i]
        self.cam = 1 - self.cam if hasattr(self, "_started") else 0
        self._started = True
        key = "cam1" if self.cam == 0 else "cam2"
        d, f, r = step.get(key, NONE)
        return frame, d, f, r


class FakeDB:
    last = None
    def __init__(self):
        self.conn = None
        self.logs = []
        FakeDB.last = self
    def log_result(self, fruit_type_id, quality_status_id, confidence_score=None):
        self.logs.append((fruit_type_id, quality_status_id, round(float(confidence_score), 3)))
    def close(self): pass


def run(script):
    conv = FakeConveyor(script)
    FakeVision.conv = conv
    api_routes.system_active = True
    api_routes.active_fruit_id = 1
    with patch.object(main, "ConveyorSystem", return_value=conv), \
         patch.object(main, "VisionSystem", FakeVision), \
         patch.object(main, "DBLogger", FakeDB):
        main.conveyor_loop()
    return conv, FakeDB.last.logs


def idle(n): return [dict(sensor=False)] * n
def fruit(n, cam1=NONE, cam2=NONE): return [dict(sensor=True, cam1=cam1, cam2=cam2)] * n


def test_l01_fresh_fruit_one_record():
    script = idle(3) + fruit(4, cam1=(False, 0.90, 0)) + fruit(4, cam1=(False, 0.96, 0)) + idle(6)
    conv, logs = run(script)
    assert logs == [(1, STATUS_FRESH, 0.96)]          
    assert conv.opened == []
    assert conv.stopped                               


def test_l02_rotten_on_second_camera_only_rejected():
    script = idle(2) + fruit(3, cam1=(False, 0.9, 0), cam2=(True, 0, 0.88)) + fruit(3, cam1=(False, 0.9, 0)) + idle(40)
    conv, logs = run(script)
    assert logs == [(1, STATUS_ROTTEN, 0.88)]
    assert len(conv.opened) == 1


def test_l03_repeated_defect_frames_single_record():
    script = idle(2) + fruit(10, cam1=(True, 0, 0.91), cam2=(True, 0, 0.93)) + idle(40)
    conv, logs = run(script)
    assert len(logs) == 1 and logs[0][1] == STATUS_ROTTEN
    assert len(conv.opened) == 1


def test_l04_sorter_closes_after_open_time():
    script = idle(2) + fruit(2, cam1=(True, 0, 0.9)) + idle(50)
    conv, logs = run(script)
    assert len(conv.opened) == 1 and len(conv.closed) == 1
    assert conv.closed[0] - conv.opened[0] == pytest.approx(SORTER_OPEN_TIME + DT, abs=DT + 1e-6)


def test_l05_false_sensor_trigger_no_record():
    script = idle(2) + fruit(6) + idle(6)               
    conv, logs = run(script)
    assert logs == [] and conv.opened == []


def test_l06_sensor_stuck_active_yolo_timeout():
    script = idle(2) + fruit(4, cam1=(False, 0.9, 0)) + fruit(30)   
    conv, logs = run(script)
    assert logs == [(1, STATUS_FRESH, 0.9)]


def test_l07_two_fruits_two_records_in_order():
    script = (idle(2) + fruit(4, cam1=(False, 0.93, 0)) + idle(6)
              + fruit(4, cam2=(True, 0, 0.85)) + idle(40))
    conv, logs = run(script)
    assert logs == [(1, STATUS_FRESH, 0.93), (1, STATUS_ROTTEN, 0.85)]


def test_l08_sensor_ignored_while_sorter_open():
    script = idle(2) + fruit(3, cam1=(True, 0, 0.9)) + idle(4) + fruit(4, cam1=(False, 0.95, 0)) + idle(40)
    conv, logs = run(script)
    assert logs == [(1, STATUS_ROTTEN, 0.9)]


def test_l09_short_sensor_dropout_tolerated():
    script = idle(2) + fruit(3, cam1=(False, 0.9, 0)) + [dict(sensor=False, cam1=(False, 0.9, 0))] + fruit(3, cam1=(False, 0.92, 0)) + idle(10)
    conv, logs = run(script)
    assert logs == [(1, STATUS_FRESH, 0.92)]


def test_l10_stop_command_pauses_simulation():
    conv = FakeConveyor(idle(5))
    FakeVision.conv = conv
    api_routes.system_active = False
    with patch.object(main, "ConveyorSystem", return_value=conv), \
         patch.object(main, "VisionSystem", FakeVision), \
         patch.object(main, "DBLogger", FakeDB), \
         patch.object(main.time, "sleep", side_effect=StopLoop()):
        main.conveyor_loop()
    conv.sim.pauseSimulation.assert_called_once()
    assert api_routes.current_status == "none"
    api_routes.system_active = True
