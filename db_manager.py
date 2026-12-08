import psycopg2
from psycopg2 import Error

class DBLogger:
    def __init__(self):
        self.conn = None
        try:
            self.conn = psycopg2.connect(
                user="postgres",
                password="postgres",
                host="localhost",
                port="5432",
                database="conveyor_db"
            )
            self.conn.autocommit = True
        except Error as e:
            print(f"Error: {e}")

    def log_result(self, fruit_type_id, quality_status_id, confidence_score=None):
        if self.conn is None:
            return
            
        try:
            cursor = self.conn.cursor()
            
            if confidence_score == 0.0:
                confidence_score = None
                
            query = """
                INSERT INTO sorting_logs (fruit_type_id, quality_status_id, confidence_score) 
                VALUES (%s, %s, %s)
            """
            cursor.execute(query, (fruit_type_id, quality_status_id, confidence_score))
            cursor.close()
        except Error as e:
            print(f"Error: {e}")
            
    def close(self):
        if self.conn:
            self.conn.close()
