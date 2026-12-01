"""Layer 4 storage: SHA-256 hash-chained audit log (SQLite or PostgreSQL)."""
import hashlib
import json
import threading
from datetime import datetime, timezone

from sqlalchemy import Column, Integer, String, Text, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Session

from . import config

engine = create_engine(config.DATABASE_URL)
_lock = threading.Lock()  # run one server process so the chain cannot fork
GENESIS = "0" * 64


class Base(DeclarativeBase):
    pass


class Audit(Base):
    __tablename__ = "audit_log"
    id = Column(Integer, primary_key=True)
    payload = Column(Text, nullable=False)
    prev_hash = Column(String(64), nullable=False, unique=True)
    hash = Column(String(64), nullable=False)


class Setting(Base):
    __tablename__ = "settings"
    key = Column(String(50), primary_key=True)
    value = Column(Text, nullable=False)


Base.metadata.create_all(engine)


def _hash(prev: str, payload: str) -> str:
    return hashlib.sha256((prev + payload).encode()).hexdigest()


def log_event(event: dict) -> int:
    event = {"time": datetime.now(timezone.utc).isoformat(), **event}
    payload = json.dumps(event, sort_keys=True)
    with _lock, Session(engine) as s:
        last = s.scalars(select(Audit).order_by(Audit.id.desc()).limit(1)).first()
        prev = last.hash if last else GENESIS
        row = Audit(payload=payload, prev_hash=prev, hash=_hash(prev, payload))
        s.add(row)
        s.commit()
        return row.id


def list_events(limit: int = 100) -> list:
    with Session(engine) as s:
        rows = s.scalars(select(Audit).order_by(Audit.id.desc()).limit(limit)).all()
        return [{"id": r.id, "hash": r.hash, **json.loads(r.payload)} for r in rows]


def verify_chain() -> dict:
    """Detects edited or deleted rows. Removing the newest rows needs an external
    copy of the head hash to detect, so the head is returned for you to record."""
    prev, count = GENESIS, 0
    with Session(engine) as s:
        for r in s.scalars(select(Audit).order_by(Audit.id)):
            if r.prev_hash != prev or r.hash != _hash(prev, r.payload):
                return {"valid": False, "broken_at_id": r.id}
            prev, count = r.hash, count + 1
    return {"valid": True, "records": count, "head": prev}


def all_payloads() -> list:
    with Session(engine) as s:
        return [json.loads(p) for p in s.scalars(select(Audit.payload))]


def get_setting(key):
    with Session(engine) as s:
        row = s.get(Setting, key)
        return row.value if row else None


def set_setting(key, value):
    with Session(engine) as s:
        s.merge(Setting(key=key, value=value))
        s.commit()
