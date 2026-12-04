"""Demo helper: edit one audit record to show tamper detection, then restore it.
Run from the backend folder, with the same DATABASE_URL as the server.
  python demo_tamper.py break      (dashboard turns red within 3 seconds)
  python demo_tamper.py restore    (dashboard goes green again)"""
import json
import sys
from pathlib import Path

from sqlalchemy import text

from app import db

BACKUP = Path(__file__).with_name(".tamper_backup.json")
action = sys.argv[1] if len(sys.argv) > 1 else ""

with db.engine.begin() as c:
    if action == "break":
        row = c.execute(text("SELECT id, payload FROM audit_log ORDER BY id LIMIT 1 OFFSET 1")).first() \
            or c.execute(text("SELECT id, payload FROM audit_log ORDER BY id LIMIT 1")).first()
        if not row:
            sys.exit("No audit records yet. Send a few messages first.")
        if BACKUP.exists():
            sys.exit("Already tampered. Run: python demo_tamper.py restore")
        BACKUP.write_text(json.dumps({"id": row.id, "payload": row.payload}))
        data = json.loads(row.payload)
        data["status"] = "allowed"
        c.execute(text("UPDATE audit_log SET payload=:p WHERE id=:i"),
                  {"p": json.dumps(data, sort_keys=True) + " ", "i": row.id})
        print(f"Edited record {row.id}. Check the dashboard.")
    elif action == "restore":
        if not BACKUP.exists():
            sys.exit("Nothing to restore.")
        saved = json.loads(BACKUP.read_text())
        c.execute(text("UPDATE audit_log SET payload=:p WHERE id=:i"), {"p": saved["payload"], "i": saved["id"]})
        BACKUP.unlink()
        print(f"Restored record {saved['id']}.")
    else:
        sys.exit(__doc__)
