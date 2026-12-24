import os
# Tests use a throwaway SQLite file, never your PostgreSQL data.
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///./test.db"
os.environ["SECRET_KEY"] = "test-secret-key-that-is-long-enough-123"
