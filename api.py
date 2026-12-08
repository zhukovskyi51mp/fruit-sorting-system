import psycopg2
from psycopg2.extras import RealDictCursor
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Conveyor API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db_connection():
    return psycopg2.connect(
        dbname="conveyor_db",
        user="postgres",
        password="postgres",
        host="localhost",
        port="5432"
    )

@app.get("/api/stats")
def get_stats():
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        query = """
            SELECT 
                COUNT(*) as total,
                COALESCE(SUM(CASE WHEN quality_status_id = 1 THEN 1 ELSE 0 END), 0) as fresh,
                COALESCE(SUM(CASE WHEN quality_status_id = 2 THEN 1 ELSE 0 END), 0) as rotten
            FROM sorting_logs
            WHERE DATE(detected_at) = CURRENT_DATE;
        """        
        cursor.execute(query)
        stats = cursor.fetchone()
        
        cursor.close()
        conn.close()
        return stats
    except Exception as e:
        return {"error": str(e)}