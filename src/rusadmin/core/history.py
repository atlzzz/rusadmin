"""Управление постоянной историей запросов."""

import json
import sqlite3
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
from threading import Lock


@dataclass
class HistoryEntry:
    """Запись истории."""
    id: Optional[int] = None
    timestamp: datetime = None
    query: str = ""
    result_type: str = ""
    command: Optional[str] = None
    code: Optional[str] = None
    explanation: Optional[str] = None
    context: str = ""
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class HistoryManager:
    """Менеджер истории запросов."""
    
    def __init__(self, db_path: Path = None):
        if db_path is None:
            db_path = Path.home() / ".config" / "rusadmin" / "history.db"
        
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()
        self._init_db()
    
    def _init_db(self) -> None:
        """Инициализировать базу данных."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    query TEXT NOT NULL,
                    result_type TEXT,
                    command TEXT,
                    code TEXT,
                    explanation TEXT,
                    context TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp ON history(timestamp)
            """)
            conn.commit()
    
    def add(self, entry: HistoryEntry) -> None:
        """Добавить запись в историю."""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO history (timestamp, query, result_type, command, code, explanation, context)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    entry.timestamp.isoformat(),
                    entry.query,
                    entry.result_type,
                    entry.command,
                    entry.code,
                    entry.explanation,
                    entry.context
                ))
                conn.commit()
    
    def get_recent(self, limit: int = 10) -> List[HistoryEntry]:
        """Получить последние записи."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM history ORDER BY timestamp DESC LIMIT ?",
                (limit,)
            )
            rows = cursor.fetchall()
            
        return [
            HistoryEntry(
                id=row["id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                query=row["query"],
                result_type=row["result_type"],
                command=row["command"],
                code=row["code"],
                explanation=row["explanation"],
                context=row["context"]
            )
            for row in rows
        ]
    
    def search(self, query: str, limit: int = 10) -> List[HistoryEntry]:
        """Поиск по истории."""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            cursor = conn.execute(
                "SELECT * FROM history WHERE query LIKE ? ORDER BY timestamp DESC LIMIT ?",
                (f"%{query}%", limit)
            )
            rows = cursor.fetchall()
            
        return [
            HistoryEntry(
                id=row["id"],
                timestamp=datetime.fromisoformat(row["timestamp"]),
                query=row["query"],
                result_type=row["result_type"],
                command=row["command"],
                code=row["code"],
                explanation=row["explanation"],
                context=row["context"]
            )
            for row in rows
        ]
    
    def clear(self) -> None:
        """Очистить историю."""
        with self._lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("DELETE FROM history")
                conn.execute("DELETE FROM sqlite_sequence WHERE name='history'")
                conn.commit()
    
    def export(self, path: Path, format: str = "json") -> None:
        """Экспортировать историю."""
        entries = self.get_recent(limit=10000)
        
        if format == "json":
            data = [
                {
                    "timestamp": e.timestamp.isoformat(),
                    "query": e.query,
                    "result_type": e.result_type,
                    "command": e.command,
                    "code": e.code,
                    "explanation": e.explanation,
                }
                for e in entries
            ]
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False))
        elif format == "txt":
            lines = []
            for e in entries:
                lines.append(f"[{e.timestamp}] {e.query}")
                if e.command:
                    lines.append(f"  Command: {e.command}")
                lines.append("")
            path.write_text("\n".join(lines))


# Глобальный экземпляр
_history_manager: Optional[HistoryManager] = None


def get_history() -> HistoryManager:
    """Получить менеджер истории."""
    global _history_manager
    if _history_manager is None:
        _history_manager = HistoryManager()
    return _history_manager
