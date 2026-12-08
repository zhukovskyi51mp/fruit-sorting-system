import cv2
import time
import threading
import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from psycopg2.extras import RealDictCursor

from config import *
from vision_processor import VisionSystem
from conveyor_controller import ConveyorSystem
from db_manager import DBLogger

import api_routes

app = FastAPI(title="Conveyor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_routes.router)

frame_lock = threading.Lock()
api_routes.init_router_globals(frame_lock)

def conveyor_loop():
    vision = VisionSystem()
    conveyor = ConveyorSystem()
    db = DBLogger()

    system_state = "IDLE"  
    last_sensor_time = 0
    defect_latched = False 
    sorting_active = False 
    action_time = 0        
    current_fresh_conf = 0.0 
    last_yolo_time = 0 
    
    was_active = True

    try:
        while True:
            if db.conn:
                try:
                    cur = db.conn.cursor(cursor_factory=RealDictCursor)
                    cur.execute("SELECT detection_model, classification_model FROM fruit_types WHERE id = %s;", (api_routes.active_fruit_id,))
                    row = cur.fetchone()
                    cur.close()
                    if row and row['detection_model'] and row['classification_model']:
                        vision.load_models_for_fruit(row['detection_model'], row['classification_model'])
                except Exception:
                    pass

            if api_routes.system_active and not was_active:
                conveyor.sim.startSimulation()
                was_active = True
            elif not api_routes.system_active and was_active:
                conveyor.sim.pauseSimulation()
                was_active = False
                api_routes.current_status = "none"
                
            if not api_routes.system_active:
                time.sleep(0.1)
                continue

            frame1, frame2 = conveyor.get_camera_frames()
            is_sensor_active, current_time = conveyor.read_sensor_and_time()
            
            if sorting_active:
                is_sensor_active = False
            
            if is_sensor_active:
                last_sensor_time = current_time
                if system_state == "IDLE":
                    system_state = "SCANNING"
                    defect_latched = False 
                    current_fresh_conf = 0.0 
                    last_yolo_time = current_time

            if system_state == "SCANNING":
                cv2.putText(frame1, "SCANNING...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
                cv2.putText(frame2, "SCANNING...", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 255), 2)
                
                frame1, def1, f_conf1, r_conf1 = vision.analyze_frame(frame1)
                frame2, def2, f_conf2, r_conf2 = vision.analyze_frame(frame2)
                
                max_fresh = max(f_conf1, f_conf2)
                max_rotten = max(r_conf1, r_conf2)
                is_defective = def1 or def2
                
                current_fresh_conf = max(current_fresh_conf, max_fresh)
                
                if max_fresh > 0 or max_rotten > 0 or is_defective:
                    last_yolo_time = current_time
                
                if is_defective or max_rotten > 0:
                    api_routes.current_status = "rotten"
                elif max_fresh > 0:
                    api_routes.current_status = "fresh"
                
                if is_defective and not defect_latched:
                    defect_latched = True
                    rotten_conf = max_rotten if max_rotten > 0 else 0.95
                    
                    db.log_result(fruit_type_id=api_routes.active_fruit_id, quality_status_id=STATUS_ROTTEN, confidence_score=float(rotten_conf))
                    conveyor.open_sorter()
                    sorting_active = True
                    action_time = current_time 
                
                if (current_time - last_yolo_time) > YOLO_LOSS_TIMEOUT:
                    if not defect_latched and current_fresh_conf > 0:
                        db.log_result(fruit_type_id=api_routes.active_fruit_id, quality_status_id=STATUS_FRESH, confidence_score=float(current_fresh_conf))
                    system_state = "IDLE"
                    api_routes.current_status = "none"
                    
                elif not is_sensor_active and (current_time - last_sensor_time) > SENSOR_LOSS_TIMEOUT:
                    if not defect_latched and current_fresh_conf > 0:
                        db.log_result(fruit_type_id=api_routes.active_fruit_id, quality_status_id=STATUS_FRESH, confidence_score=float(current_fresh_conf))
                    system_state = "IDLE" 
                    api_routes.current_status = "none"
            else:
                api_routes.current_status = "none"
                    
            if sorting_active and (current_time - action_time > SORTER_OPEN_TIME):
                conveyor.close_sorter()
                sorting_active = False
            
            ret1, buf1 = cv2.imencode('.jpg', frame1)
            ret2, buf2 = cv2.imencode('.jpg', frame2)
            
            if ret1 and ret2:
                with frame_lock:
                    api_routes.current_frame_1 = buf1.tobytes()
                    api_routes.current_frame_2 = buf2.tobytes()

    except Exception as e:
        print(f"Error: {e}")
    finally:
        conveyor.stop_simulation()
        db.close() 

@app.on_event("startup")
def startup_event():
    t = threading.Thread(target=conveyor_loop, daemon=True)
    t.start()

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=False)