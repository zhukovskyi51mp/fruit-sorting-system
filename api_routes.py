import time
import os
import cv2
from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from psycopg2.extras import RealDictCursor

from db_manager import DBLogger

router = APIRouter()

current_frame_1 = None
current_frame_2 = None
frame_lock = None
system_active = True
current_status = "none"
active_fruit_id = 1

def init_router_globals(lock_obj):
    global frame_lock
    frame_lock = lock_obj

def generate_video_stream(camera_id: int):
    while True:
        with frame_lock:
            frame = current_frame_2 if camera_id == 2 else current_frame_1
        
        if frame is not None:
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        time.sleep(0.03)

@router.get("/api/video_feed")
def video_feed(cam: int = 1):
    return StreamingResponse(generate_video_stream(cam), media_type="multipart/x-mixed-replace; boundary=frame")

@router.get("/api/status")
def get_system_status():
    global current_status
    return {"status": current_status}

@router.get("/api/fruits")
def get_fruits():
    db = DBLogger()
    if not db.conn:
        return []
    try:
        cursor = db.conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT id, name, description, detection_model, classification_model FROM fruit_types;")
        fruits = cursor.fetchall()
        cursor.close()
        return fruits
    except Exception as e:
        return []
    finally:
        db.close()

@router.post("/api/fruits/active")
def set_active_fruit(data: dict):
    global active_fruit_id
    active_fruit_id = int(data.get("fruit_id", 1))
    return {"status": "success", "active_fruit_id": active_fruit_id}

@router.post("/api/fruits/upload")
async def upload_fruit(
    name: str = Form(...),
    description: str = Form(""),
    detector_file: UploadFile = File(...),
    classifier_file: UploadFile = File(...)
):
    det_filename = detector_file.filename
    cls_filename = classifier_file.filename
    
    det_path = os.path.join(os.getcwd(), det_filename)
    cls_path = os.path.join(os.getcwd(), cls_filename)
    
    try:
        with open(det_path, "wb") as buffer:
            buffer.write(await detector_file.read())
            
        with open(cls_path, "wb") as buffer:
            buffer.write(await classifier_file.read())
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Помилка збереження файлів: {str(e)}")

    db = DBLogger()
    if not db.conn:
        raise HTTPException(status_code=500, detail="Немає підключення до БД")
    
    try:
        cursor = db.conn.cursor()
        query = """
            INSERT INTO fruit_types (name, description, detection_model, classification_model)
            VALUES (%s, %s, %s, %s) RETURNING id;
        """
        cursor.execute(query, (name, description, det_filename, cls_filename))
        new_id = cursor.fetchone()[0]
        cursor.close()
        db.conn.commit()
        return {"status": "success", "id": new_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Помилка БД: {str(e)}")
    finally:
        db.close()

@router.delete("/api/fruits/delete/{fruit_id}")
def delete_fruit(fruit_id: int):
    global active_fruit_id
    db = DBLogger()
    if not db.conn:
        raise HTTPException(status_code=500, detail="Немає підключення до БД")
    
    try:
        cursor = db.conn.cursor(cursor_factory=RealDictCursor)
        
        cursor.execute("SELECT detection_model, classification_model FROM fruit_types WHERE id = %s;", (fruit_id,))
        fruit = cursor.fetchone()
        
        if not fruit:
            raise HTTPException(status_code=404, detail="Фрукт не знайдено")
            
        det_model = fruit['detection_model']
        cls_model = fruit['classification_model']

        cursor.execute("DELETE FROM sorting_logs WHERE fruit_type_id = %s;", (fruit_id,))

        cursor.execute("DELETE FROM fruit_types WHERE id = %s;", (fruit_id,))
        
        db.conn.commit()
        cursor.close()

        if det_model:
            det_path = os.path.join(os.getcwd(), det_model)
            if os.path.exists(det_path):
                try:
                    os.remove(det_path)
                except Exception:
                    pass

        if cls_model:
            cls_path = os.path.join(os.getcwd(), cls_model)
            if os.path.exists(cls_path):
                try:
                    os.remove(cls_path)
                except Exception:
                    pass

        if active_fruit_id == fruit_id:
            active_fruit_id = 1

        return {"status": "success"}
    except Exception as e:
        db.conn.rollback()
        raise HTTPException(status_code=500, detail=f"Помилка видалення: {str(e)}")
    finally:
        db.close()

@router.get("/api/stats/today")
def get_stats(period: str = "day", fruit_id: int = 1):
    db = DBLogger()
    if not db.conn:
        return {"error": "Немає підключення до БД"}
    try:
        cursor = db.conn.cursor(cursor_factory=RealDictCursor)
        
        if period == "hour":
            time_condition = "detected_at >= NOW() - INTERVAL '1 hour'"
        elif period == "week":
            time_condition = "detected_at >= CURRENT_DATE - INTERVAL '7 days'"
        else: 
            time_condition = "DATE(detected_at) = CURRENT_DATE"

        query = f"""
            SELECT 
                COUNT(*) as total,
                COALESCE(SUM(CASE WHEN quality_status_id = 1 THEN 1 ELSE 0 END), 0) as fresh,
                COALESCE(SUM(CASE WHEN quality_status_id = 2 THEN 1 ELSE 0 END), 0) as rotten
            FROM sorting_logs
            WHERE {time_condition} AND fruit_type_id = %s;
        """
        cursor.execute(query, (fruit_id,))
        stats = cursor.fetchone()
        cursor.close()
        return stats
    except Exception as e:
        return {"error": str(e)}
    finally:
        db.close()

@router.get("/api/stats/history")
def get_history_stats(period: str = "day", fruit_id: int = 1):
    db = DBLogger()
    if not db.conn:
        return {"error": "Немає підключення до БД"}
    try:
        cursor = db.conn.cursor(cursor_factory=RealDictCursor)
        
        if period == "hour":
            query = """
                SELECT 
                    TO_CHAR(detected_at, 'HH24:MI') as label, 
                    SUM(CASE WHEN quality_status_id = 1 THEN 1 ELSE 0 END) as fresh,
                    SUM(CASE WHEN quality_status_id = 2 THEN 1 ELSE 0 END) as rotten,
                    COUNT(*) as total
                FROM sorting_logs
                WHERE detected_at >= DATE_TRUNC('hour', NOW()) 
                  AND detected_at < DATE_TRUNC('hour', NOW()) + INTERVAL '1 hour'
                  AND fruit_type_id = %s
                GROUP BY TO_CHAR(detected_at, 'HH24:MI')
                ORDER BY label;
            """
        elif period == "week":
            query = """
                SELECT 
                    TO_CHAR(detected_at::date, 'DD.MM') as label, 
                    SUM(CASE WHEN quality_status_id = 1 THEN 1 ELSE 0 END) as fresh,
                    SUM(CASE WHEN quality_status_id = 2 THEN 1 ELSE 0 END) as rotten,
                    COUNT(*) as total
                FROM sorting_logs
                WHERE detected_at >= CURRENT_DATE - INTERVAL '6 days'
                  AND fruit_type_id = %s
                GROUP BY detected_at::date
                ORDER BY detected_at::date;
            """
        else: 
            query = """
                SELECT 
                    TO_CHAR(detected_at, 'HH24:00') as label, 
                    SUM(CASE WHEN quality_status_id = 1 THEN 1 ELSE 0 END) as fresh,
                    SUM(CASE WHEN quality_status_id = 2 THEN 1 ELSE 0 END) as rotten,
                    COUNT(*) as total
                FROM sorting_logs
                WHERE detected_at >= CURRENT_DATE 
                  AND detected_at < CURRENT_DATE + INTERVAL '1 day'
                  AND fruit_type_id = %s
                GROUP BY TO_CHAR(detected_at, 'HH24:00')
                ORDER BY label;
            """
            
        cursor.execute(query, (fruit_id,))
        rows = cursor.fetchall()
        cursor.close()
        return rows
    except Exception as e:
        return {"error": str(e)}
    finally:
        db.close()

@router.post("/api/control/{command}")
def control_system(command: str):
    import api_routes
    if command == "start":
        api_routes.system_active = True
        return {"status": "started"}
    elif command == "stop":
        api_routes.system_active = False
        api_routes.current_status = "none"
        return {"status": "stopped"}
    return {"error": "Невідома команда"}