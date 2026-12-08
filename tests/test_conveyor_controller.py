import numpy as np
import pytest
from unittest.mock import MagicMock, patch

import conveyor_controller
from config import SORTER_ANGLE_OPEN, SORTER_ANGLE_CLOSED


@pytest.fixture
def conv():
    sim = MagicMock()
    handles = {"/visionSensor": 11, "/visionSensor2": 12, "/proximitySensor": 13,
               "/Cylinder/Revolute_joint": 14}
    sim.getObject.side_effect = lambda p: handles[p]
    client = MagicMock()
    client.require.return_value = sim
    with patch.object(conveyor_controller, "RemoteAPIClient", return_value=client):
        c = conveyor_controller.ConveyorSystem()
    return c, sim


def test_c01_init_gets_handles_and_starts(conv):
    c, sim = conv
    assert (c.vision_sensor1, c.vision_sensor2, c.prox_sensor, c.joint) == (11, 12, 13, 14)
    sim.startSimulation.assert_called_once()


def test_c02_frame_flipped_and_converted_to_bgr(conv):
    c, sim = conv
    w, h = 4, 3
    img = np.zeros((h, w, 3), dtype=np.uint8)
    img[0, :] = [255, 0, 0]         
    sim.getVisionSensorImg.return_value = (img.tobytes(), [w, h])
    f1, f2 = c.get_camera_frames()
    assert f1.shape == (h, w, 3)
    assert (f1[h - 1, 0] == [0, 0, 255]).all()  
    assert (f1[0, 0] == [0, 0, 0]).all()


def test_c03_sensor_active(conv):
    c, sim = conv
    sim.readProximitySensor.return_value = (1, 0.12, [0, 0, 0.12], 77, [0, 0, 1])
    sim.getSimulationTime.return_value = 12.5
    assert c.read_sensor_and_time() == (True, 12.5)


def test_c04_sensor_inactive(conv):
    c, sim = conv
    sim.readProximitySensor.return_value = (0, 0.0, [0, 0, 0], -1, [0, 0, 0])
    sim.getSimulationTime.return_value = 3.0
    assert c.read_sensor_and_time() == (False, 3.0)


def test_c05_open_close_sorter(conv):
    c, sim = conv
    c.open_sorter()
    sim.setJointTargetPosition.assert_called_with(14, SORTER_ANGLE_OPEN)
    c.close_sorter()
    sim.setJointTargetPosition.assert_called_with(14, SORTER_ANGLE_CLOSED)


def test_c06_stop_simulation(conv):
    c, sim = conv
    c.stop_simulation()
    sim.stopSimulation.assert_called_once()
