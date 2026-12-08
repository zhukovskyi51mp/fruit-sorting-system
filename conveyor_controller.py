import cv2
import numpy as np
from coppeliasim_zmqremoteapi_client import RemoteAPIClient
from config import *

class ConveyorSystem:
    def __init__(self):
        self.client = RemoteAPIClient()
        self.sim = self.client.require('sim')
        
        self.vision_sensor1 = self.sim.getObject('/visionSensor')
        self.vision_sensor2 = self.sim.getObject('/visionSensor2')
        self.prox_sensor = self.sim.getObject('/proximitySensor')
        self.joint = self.sim.getObject('/Cylinder/Revolute_joint')
        
        self.sim.startSimulation()

    def _get_single_frame(self, sensor_handle):
        img, res = self.sim.getVisionSensorImg(sensor_handle)
        img = np.frombuffer(img, dtype=np.uint8).reshape(res[1], res[0], 3)
        img = cv2.flip(img, 0)
        return cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    def get_camera_frames(self):
        frame1 = self._get_single_frame(self.vision_sensor1)
        frame2 = self._get_single_frame(self.vision_sensor2)
        return frame1, frame2

    def read_sensor_and_time(self):
        res_prox, dist, point, _, _ = self.sim.readProximitySensor(self.prox_sensor)
        current_time = self.sim.getSimulationTime()
        return (res_prox > 0), current_time

    def open_sorter(self):
        self.sim.setJointTargetPosition(self.joint, SORTER_ANGLE_OPEN)

    def close_sorter(self):
        self.sim.setJointTargetPosition(self.joint, SORTER_ANGLE_CLOSED)

    def stop_simulation(self):
        self.sim.stopSimulation()