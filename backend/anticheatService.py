from datetime import datetime, timedelta
from database import get_conn

class AntiCheatservice:
    
    def __init__(self):
        self.max_flips_per_minute = 30
    
    def validate_flips(self, user_id: int, num_flips: int) -> tuple[bool, str]:
        
        if num_flips <= 0:
            return False, "Number of flips must be positive"
        if num_flips > 100:
            return False, "Maximum 100 flips per request"
        
        conn = get_conn()
        cursor = conn.cursor()
        
        one_minute_ago = datetime.now() - timedelta(minutes=1)
        cursor.execute("""
            SELECT COALESCE(SUM(flips_requested), 0) as total 
            FROM Flip_history 
            WHERE user_id = ? AND flip_time > ?
        """, (user_id, one_minute_ago))
        
        result = cursor.fetchone()
        conn.close()
        
        total_flips = result['total'] if result else 0
        
        if total_flips + num_flips > self.max_flips_per_minute:
            return False, f"Rate limit exceeded. Max {self.max_flips_per_minute} flips per minute"
        
        return True, "OK"
    
    def record_flips(self, user_id: int, num_flips: int):
    
        conn = get_conn()
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO Flip_history (user_id, flips_requested, flip_time)
            VALUES (?, ?, ?)
        """, (user_id, num_flips, datetime.now()))
        conn.commit()
        conn.close()

        
        return True, "OK"

    
anti_cheat = AntiCheatservice()