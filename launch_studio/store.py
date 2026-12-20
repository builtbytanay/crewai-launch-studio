import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from .schemas import RunResult


class RunStore:
    """Small single-instance result store; inputs and provider errors are not persisted."""

    def __init__(self, path):
        self.path = str(path)
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            connection.execute('PRAGMA journal_mode=WAL')
            connection.execute('CREATE TABLE IF NOT EXISTS runs '
                               '(id TEXT PRIMARY KEY, result TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)')

    @contextmanager
    def connect(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as connection:
            with connection:
                yield connection

    def put(self, result: RunResult):
        with self.connect() as connection:
            connection.execute('INSERT INTO runs(id, result) VALUES (?, ?)',
                               (result.run_id, result.model_dump_json()))

    def get(self, run_id):
        with self.connect() as connection:
            row = connection.execute('SELECT result FROM runs WHERE id=?', (run_id,)).fetchone()
        return RunResult.model_validate_json(row[0]) if row else None
