"""SQLite persistence with versioning."""
from __future__ import annotations
import json, sqlite3, threading, logging
from datetime import datetime
from pathlib import Path
from contextlib import contextmanager
from typing import Optional

_DB_PATH = Path("nexuspi.db")
_local = threading.local()

def _conn() -> sqlite3.Connection:
    if not hasattr(_local, "c"):
        _local.c = sqlite3.connect(str(_DB_PATH), check_same_thread=False)
        _local.c.row_factory = sqlite3.Row
        _local.c.execute("PRAGMA journal_mode=WAL")
    return _local.c

@contextmanager
def get_db():
    c = _conn()
    try: yield c; c.commit()
    except: c.rollback(); raise

def init_db():
    with get_db() as c:
        c.executescript("""
            CREATE TABLE IF NOT EXISTS products (
                id TEXT PRIMARY KEY, mfg_part_num TEXT DEFAULT '',
                name TEXT NOT NULL, original_text TEXT DEFAULT '',
                brand TEXT DEFAULT '', manufacturer TEXT DEFAULT '',
                classification TEXT, fields TEXT NOT NULL,
                validation TEXT NOT NULL, overall_conf REAL DEFAULT 0,
                quality_score REAL DEFAULT 0, enriched_at TEXT NOT NULL,
                latency_ms REAL DEFAULT 0, is_current INTEGER DEFAULT 1
            );
            CREATE INDEX IF NOT EXISTS idx_cur ON products(is_current);
        """)

def save_product(d: dict):
    pid = d["id"]; now = datetime.utcnow().isoformat()+"Z"
    with get_db() as c:
        c.execute("UPDATE products SET is_current=0 WHERE id=?", (pid,))
        c.execute("""INSERT OR REPLACE INTO products
            (id,mfg_part_num,name,original_text,brand,manufacturer,
             classification,fields,validation,overall_conf,quality_score,enriched_at,latency_ms,is_current)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,1)""",
            (pid,d.get("mfg_part_num",""),d["name"],d["original_text"],
             d.get("brand",""),d.get("manufacturer",""),
             json.dumps(d["classification"]),json.dumps(d["fields"]),
             json.dumps(d["validation"]),d["overall_confidence"],
             d["quality_score"],d["enriched_at"],d["pipeline_latency_ms"]))
    return pid

def get_product(pid): 
    with get_db() as c:
        r=c.execute("SELECT * FROM products WHERE id=? AND is_current=1",(pid,)).fetchone()
        return _to_dict(r) if r else None

def list_products(): 
    with get_db() as c:
        return [_to_dict(r) for r in c.execute("SELECT * FROM products WHERE is_current=1 ORDER BY enriched_at DESC").fetchall()]

def clear_all():
    with get_db() as c:
        c.execute("UPDATE products SET is_current=0 WHERE is_current=1")

def get_stats():
    with get_db() as c:
        t=c.execute("SELECT COUNT(*) as n FROM products WHERE is_current=1").fetchone()["n"]
        if t==0: return {"total_products":0,"validation_pass":0,"avg_confidence":0,"total_fields":0,"categories":{},"validation_distribution":{"critical":0,"warning":0,"info":0}}
        p=c.execute("SELECT COUNT(*) as n FROM products WHERE is_current=1 AND quality_score>=70").fetchone()["n"]
        a=c.execute("SELECT AVG(overall_conf) as a FROM products WHERE is_current=1").fetchone()["a"] or 0
        f=c.execute("SELECT SUM(json_array_length(fields)) as f FROM products WHERE is_current=1").fetchone()["f"] or 0
        cats={}
        for r in c.execute("SELECT json_extract(classification,'$.name') as cat, COUNT(*) as n FROM products WHERE is_current=1 GROUP BY cat").fetchall():
            if r["cat"]: cats[r["cat"]]=r["n"]
        return {"total_products":t,"validation_pass":p,"avg_confidence":round(a,4),"total_fields":f,"categories":cats,"validation_distribution":{"critical":0,"warning":0,"info":0}}

def get_all_issues(severity=None):
    with get_db() as c:
        rows=c.execute("SELECT id,name,validation,quality_score FROM products WHERE is_current=1").fetchall()
    issues=[]
    for r in rows:
        v=json.loads(r["validation"])
        for i in v.get("issues",[]):
            if severity and i.get("severity")!=severity: continue
            issues.append({"product_id":r["id"],"product_name":r["name"],"validation_score":r["quality_score"],**i})
    return issues

def _to_dict(r):
    return {"id":r["id"],"mfg_part_num":r["mfg_part_num"],"name":r["name"],"original_text":r["original_text"],
            "brand":r["brand"],"manufacturer":r["manufacturer"],"classification":json.loads(r["classification"]),
            "fields":json.loads(r["fields"]),"validation":json.loads(r["validation"]),
            "overall_confidence":r["overall_conf"],"quality_score":r["quality_score"],
            "enriched_at":r["enriched_at"],"pipeline_latency_ms":r["latency_ms"]}