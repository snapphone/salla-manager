"""Shared pytest configuration for backend tests."""
import os
import sys
from pathlib import Path

os.environ.setdefault("API_KEY", "test-service-api-key")
os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://test:test@localhost/test")

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))
