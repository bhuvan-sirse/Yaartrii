"""SQLite locally, remote libSQL on Vercel. Both expose named query results."""
import os
import sqlite3
from pathlib import Path

class RemoteCursor:
    def __init__(self, cursor):
        self.cursor = cursor

    @property
    def rowcount(self):
        return self.cursor.rowcount

    def named(self, row):
        return dict(zip((column[0] for column in self.cursor.description), row))

    def fetchone(self):
        row = self.cursor.fetchone()
        return self.named(row) if row is not None else None

    def fetchall(self):
        return [self.named(row) for row in self.cursor.fetchall() or []]

    def __iter__(self):
        return iter(self.fetchall())

class RemoteDatabase:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, parameters=()):
        return RemoteCursor(self.connection.execute(sql, parameters))

    def executescript(self, script):
        self.connection.executescript(script)

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()

def open_database(path: Path):
    url = os.environ.get("TURSO_DATABASE_URL")
    if url:
        import libsql
        return RemoteDatabase(libsql.connect(url, auth_token=os.environ["TURSO_AUTH_TOKEN"]))
    if os.environ.get("VERCEL"):
        raise RuntimeError("Configure TURSO_DATABASE_URL and TURSO_AUTH_TOKEN for persistent data.")
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    return connection
