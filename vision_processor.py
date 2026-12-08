import cv2
from ultralytics import YOLO
from config import *

class VisionSystem:
    def __init__(self):
        self.current_det_model = DETECTOR_MODEL
        self.current_cls_model = CLASSIFIER_MODEL
        self.detector = YOLO(self.current_det_model)
        self.classifier = YOLO(self.current_cls_model)

    def load_models_for_fruit(self, det_path, cls_path):
        if not det_path or not cls_path:
            return
        if det_path != self.current_det_model or cls_path != self.current_cls_model:
            self.current_det_model = det_path
            self.current_cls_model = cls_path
            self.detector = YOLO(self.current_det_model)
            self.classifier = YOLO(self.current_cls_model)

    def analyze_frame(self, frame):
        annotated_frame = frame.copy()
        is_defective_frame = False
        
        max_fresh_conf = 0.0
        max_rotten_conf = 0.0
        
        results = self.detector(annotated_frame, verbose=False)[0]
        
        for box in results.boxes:
            conf = float(box.conf[0])
            if conf < CONFIDENCE_THRESHOLD:
                continue 
                
            xyxy = box.xyxy[0].cpu().numpy().astype(int)
            x1, y1, x2, y2 = xyxy
            
            cropped = annotated_frame[y1:y2, x1:x2]
            if cropped.size == 0:
                continue
                
            cropped_resized = cv2.resize(cropped, CROP_SIZE)
            
            class_results = self.classifier(cropped_resized, verbose=False)[0]
            
            if class_results.probs is not None:
                class_probs = class_results.probs.data.cpu().numpy()
                class_id = int(class_probs.argmax())
                class_conf = float(class_probs[class_id])
                class_label = self.classifier.names[class_id]
            else:
                class_label = "unknown"
                class_conf = 0.0
            
            label_lower = class_label.lower()
            if "rotten" in label_lower or "defect" in label_lower:
                is_defective_frame = True
                color = (0, 0, 255)
                max_rotten_conf = max(max_rotten_conf, class_conf)
            else:
                color = (0, 255, 0)
                max_fresh_conf = max(max_fresh_conf, class_conf)
            
            cv2.rectangle(annotated_frame, (x1, y1), (x2, y2), color, 2)
            text = f"{class_label} {class_conf:.2f}"
            cv2.putText(annotated_frame, text, (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)
            
        return annotated_frame, is_defective_frame, max_fresh_conf, max_rotten_conf




    