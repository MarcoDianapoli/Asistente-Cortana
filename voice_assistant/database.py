import sqlite3
import threading
import time
from datetime import datetime
from typing import List, Dict, Optional
import os

class ReminderDatabase:
    def __init__(self, db_path: str = "reminders.db"):
        self.db_path = db_path
        self.lock = threading.Lock()
        self._init_database()
    
    def _init_database(self):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS reminders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    task TEXT NOT NULL,
                    scheduled_time TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    completed INTEGER DEFAULT 0,
                    dismissed INTEGER DEFAULT 0
                )
            """)
            conn.commit()
            conn.close()
    
    def add_reminder(self, task: str, scheduled_time: str) -> int:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            created_at = datetime.now().isoformat()
            cursor.execute(
                "INSERT INTO reminders (task, scheduled_time, created_at) VALUES (?, ?, ?)",
                (task, scheduled_time, created_at)
            )
            reminder_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return reminder_id
    
    def get_pending_reminders(self) -> List[Dict]:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            cursor.execute("""
                SELECT id, task, scheduled_time, created_at 
                FROM reminders 
                WHERE completed = 0 AND dismissed = 0 AND scheduled_time <= ?
                ORDER BY scheduled_time ASC
            """, (now,))
            rows = cursor.fetchall()
            conn.close()
            
            return [
                {
                    "id": row[0],
                    "task": row[1],
                    "scheduled_time": row[2],
                    "created_at": row[3]
                }
                for row in rows
            ]
    
    def get_upcoming_reminders(self, limit: int = 10) -> List[Dict]:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            now = datetime.now().isoformat()
            cursor.execute("""
                SELECT id, task, scheduled_time, created_at 
                FROM reminders 
                WHERE completed = 0 AND dismissed = 0 AND scheduled_time > ?
                ORDER BY scheduled_time ASC
                LIMIT ?
            """, (now, limit))
            rows = cursor.fetchall()
            conn.close()
            
            return [
                {
                    "id": row[0],
                    "task": row[1],
                    "scheduled_time": row[2],
                    "created_at": row[3]
                }
                for row in rows
            ]
    
    def mark_completed(self, reminder_id: int):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE reminders SET completed = 1 WHERE id = ?",
                (reminder_id,)
            )
            conn.commit()
            conn.close()
    
    def dismiss_reminder(self, reminder_id: int):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE reminders SET dismissed = 1 WHERE id = ?",
                (reminder_id,)
            )
            conn.commit()
            conn.close()
    
    def delete_reminder(self, reminder_id: int):
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
            conn.commit()
            conn.close()
    
    def get_all_reminders(self) -> List[Dict]:
        with self.lock:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, task, scheduled_time, created_at, completed, dismissed
                FROM reminders
                ORDER BY scheduled_time DESC
                LIMIT 50
            """)
            rows = cursor.fetchall()
            conn.close()
            
            return [
                {
                    "id": row[0],
                    "task": row[1],
                    "scheduled_time": row[2],
                    "created_at": row[3],
                    "completed": bool(row[4]),
                    "dismissed": bool(row[5])
                }
                for row in rows
            ]


class ReminderScheduler:
    def __init__(self, db: ReminderDatabase, on_reminder_triggered):
        self.db = db
        self.on_reminder_triggered = on_reminder_triggered
        self.running = False
        self.thread = None
        self.check_interval = 10
    
    def start(self):
        if not self.running:
            self.running = True
            self.thread = threading.Thread(target=self._scheduler_loop, daemon=True)
            self.thread.start()
            print("[Scheduler] Hilo de recordatorios iniciado")
    
    def stop(self):
        self.running = False
        if self.thread:
            self.thread.join(timeout=2)
        print("[Scheduler] Hilo de recordatorios detenido")
    
    def _scheduler_loop(self):
        while self.running:
            try:
                pending = self.db.get_pending_reminders()
                for reminder in pending:
                    self.on_reminder_triggered(reminder)
            except Exception as e:
                print(f"[Scheduler] Error al revisar recordatorios: {e}")
            
            time.sleep(self.check_interval)
    
    def parse_time(self, time_str: str) -> Optional[datetime]:
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%H:%M:%S",
            "%H:%M",
        ]
        
        for fmt in formats:
            try:
                dt = datetime.strptime(time_str, fmt)
                if dt.year == 1900:
                    now = datetime.now()
                    dt = dt.replace(year=now.year, month=now.month, day=now.day)
                return dt
            except ValueError:
                continue
        
        return None