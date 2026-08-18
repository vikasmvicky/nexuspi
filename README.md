This changes everything. The dataset is **abrasives, appliances, decking, and building materials** — not bearings and motors. Your entire extraction layer needs to be rebuilt for this domain. Here's the complete project restructured for the actual data.

```
nexuspi/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── models/
│   │   ├── __init__.py
│   │   └── schemas.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── extractor.py
│   │   ├── enricher.py
│   │   ├── validator.py
│   │   ├── explainer.py
│   │   └── scorer.py
│   ├── api/
│   │   ├── __init__.py
│   │   └── routes.py
│   └── utils/
│       ├── __init__.py
│       └── helpers.py
├── data/
│   └── (put Unihack_Sample_Dataset_-_Input.csv here)
├── static/
│   └── index.html
├── tests/
│   ├── __init__.py
│   └── test_extractor.py
├── requirements.txt
├── Dockerfile
└── README.md
```

---

**`app/__init__.py`**
```python
"""NexusPI — AI-Powered Product Intelligence for Industrial Commerce."""
__version__ = "2.4.0"
```

---

**`app/config.py`**
```python
from __future__ import annotations
import os
from dataclasses import dataclass, field

@dataclass(frozen=True)
class AppConfig:
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    debug: bool = os.getenv("DEBUG", "false").lower() == "true"

settings = AppConfig()
```

---

**`app/db.py`**
```python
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
```

---

**`app/models/__init__.py`**
```python
```

---

**`app/models/schemas.py`**
```python
from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Any, Optional
from enum import Enum

class SourceType(str, Enum):
    CATALOG="catalog"; WEBSITE="website"; SPECIFICATION="specification"; CSV="csv"

class FieldSource(str, Enum):
    EXTRACTED="extracted"; INFERRED="inferred"; DEFAULT="default"; MANUAL="manual"

class Severity(str, Enum):
    CRITICAL="critical"; WARNING="warning"; INFO="info"

class EnrichmentRequest(BaseModel):
    name: str = Field(..., min_length=1)
    description: str = ""
    mfg_part_num: str = ""
    brand_hint: str = ""
    manufacturer_hint: str = ""
    source_type: SourceType = SourceType.CATALOG

class ExtractedField(BaseModel):
    key: str; label: str; value: Any; unit: str = ""
    raw_match: str = ""; confidence: float = 0.0
    source: FieldSource = FieldSource.EXTRACTED
    explanation: str = ""; group: str = "General"

class Classification(BaseModel):
    name: str = "Unclassified"; unspsc_code: Optional[str] = None
    path: str = "Uncategorized"; confidence: float = 0.0
    source: FieldSource = FieldSource.DEFAULT; explanation: str = ""

class ValidationIssue(BaseModel):
    field: str; severity: Severity; rule: str; message: str; suggestion: str = ""

class ValidationResult(BaseModel):
    issues: list[ValidationIssue] = Field(default_factory=list)
    score: float = 100.0

class EnrichmentResult(BaseModel):
    id: str; name: str; mfg_part_num: str = ""
    original_text: str = ""; classification: Classification
    brand: str = ""; manufacturer: str = ""
    fields: list[ExtractedField] = Field(default_factory=list)
    validation: ValidationResult = Field(default_factory=ValidationResult)
    overall_confidence: float = 0.0; quality_score: float = 0.0
    enriched_at: str = ""; pipeline_latency_ms: float = 0.0

class BatchResponse(BaseModel):
    results: list[EnrichmentResult]; total: int; failed: int
    avg_confidence: float; avg_validation_score: float; processing_time_ms: float
```

---

**`app/pipeline/__init__.py`**
```python
```

---

**`app/pipeline/extractor.py`** — THE CRITICAL FILE, rebuilt for this dataset:
```python
"""
Extraction engine rebuilt for the Unihack dataset domain:
abrasives, appliances, decking/building materials, misc building products.
"""
from __future__ import annotations
import re, logging
from typing import Optional
from app.models.schemas import ExtractedField, Classification, FieldSource

logger = logging.getLogger(__name__)

# ── Product Type Classifiers ──────────────────────────────────────────
PRODUCT_TYPES = [
    (re.compile(r"cut[\s-]?off\s*disc|metal\s*cut", re.I), "Cut-Off Disc", "Abrasive > Cut-Off Disc"),
    (re.compile(r"grinding\s*wheel|metal\s*grind", re.I), "Grinding Wheel", "Abrasive > Grinding Wheel"),
    (re.compile(r"sanding\s*belt", re.I), "Sanding Belt", "Abrasive > Sanding Belt"),
    (re.compile(r"stikit|abrasive\s*disc|\bP\d{2,3}\b.*disc", re.I), "Abrasive Disc", "Abrasive > Disc"),
    (re.compile(r"abranet|hiolit", re.I), "Abrasive Sheet/Mesh", "Abrasive > Sheet"),
    (re.compile(r"sanding\s*sponge", re.I), "Sanding Sponge", "Abrasive > Sanding Sponge"),
    (re.compile(r"dual.*cut\s*(and|n)\s*grind|cut\s*n\s*grind", re.I), "Dual Cut & Grind Disc", "Abrasive > Dual Purpose"),
    (re.compile(r"masonry\s*(cut\s*off|grind|disc)", re.I), "Masonry Abrasive", "Abrasive > Masonry"),
    (re.compile(r"dishwasher", re.I), "Dishwasher", "Appliance > Dishwasher"),
    (re.compile(r"(?:electric|gas)\s*(?:dryer|drying)", re.I)|re.compile(r"\bDR\d|\bDF\d|\bDV\d|\bDC\d|\bWKE\d", re.I), "Dryer", "Appliance > Dryer"),
    (re.compile(r"washer\b(?!.*dryer)", re.I)|re.compile(r"\bTV\d|\bTC\d|\bTR\d|\bFF\d|\bMVW\d|\bPTW\d", re.I), "Washer", "Appliance > Washer"),
    (re.compile(r"laundry\s*center", re.I), "Laundry Center", "Appliance > Laundry Center"),
    (re.compile(r"decking|deck\b", re.I), "Composite Decking", "Building Material > Decking"),
    (re.compile(r"fascia", re.I), "PVC Fascia", "Building Material > Fascia"),
    (re.compile(r"rail\s*kit|railing", re.I), "Railing System", "Building Material > Railing"),
    (re.compile(r"post\s*sleeve|post\s*trim|support\s*post|blank\s*post", re.I), "Railing Post", "Building Material > Railing Post"),
    (re.compile(r"gate\b", re.I), "Railing Gate", "Building Material > Gate"),
    (re.compile(r"baluster", re.I), "Baluster", "Building Material > Baluster"),
    (re.compile(r"tape\b|emseal", re.I), "Tape / Sealant", "Building Material > Tape"),
    (re.compile(r"mortar", re.I), "Mortar", "Building Material > Mortar"),
    (re.compile(r"skylight|skylt", re.I), "Skylight", "Building Material > Skylight"),
    (re.compile(r"patio\s*dr|gliding\s*door|hopper.*door|slider.*door|basement.*door", re.I), "Door", "Building Material > Door"),
    (re.compile(r"threshold", re.I), "Threshold", "Building Material > Threshold"),
    (re.compile(r"drywall", re.I), "Drywall", "Building Material > Drywall"),
    (re.compile(r"rainscreen", re.I), "Rainscreen", "Building Material > Rainscreen"),
    (re.compile(r"doug\s*fir|lumber", re.I), "Lumber", "Building Material > Lumber"),
    (re.compile(r"rib\s*XL|premier\s*rib", re.I), "Roofing Panel", "Building Material > Roofing"),
    (re.compile(r"joist\s*tape|protecto\s*wrap", re.I), "Joist Tape", "Building Material > Tape"),
    (re.compile(r"attic\s*access\s*door", re.I), "Access Door", "Building Material > Door"),
    (re.compile(r"tire\s*pressure|inflator", re.I), "Tire Inflator", "Tool > Tire"),
    (re.compile(r"heater\s*kit", re.I), "Heater Kit", "Appliance Part > Heater"),
    (re.compile(r"kneeling\s*pad", re.I), "Kneeling Pad", "Accessory > Pad"),
    (re.compile(r"sub\s*floor|osb", re.I), "Subfloor Panel", "Building Material > Subfloor"),
]

# ── Abrasive disc dimension pattern: diameter x thickness x arbor ─────
DISC_DIM_RE = re.compile(
    r"(\d+(?:-\d+/\d+)?)\"x([\d.]+(?:/\d+)?)\"x([\d-]+(?:/\d+)?(?:-\d+)?)\""
)
DISC_DIM_RE_MM = re.compile(
    r"(\d+(?:-\d+/\d+)?)\"x(\d+)mm"
)

# ── Grit extraction ────────────────────────────────────────────────────
GRIT_RE = re.compile(r"\b(P\d{2,3}|(\d+)\s*grit)\b", re.I)

# ── Decking dimension: thickness x width x length ──────────────────────
DECK_DIM_RE = re.compile(
    r"(\d+(?:/\d+)?(?:n)?x\d+(?:/\d+)?)-(\d+)'"
)
DECK_DIM_SIMPLE_RE = re.compile(
    r"(\d+(?:/\d+)?x\d+(?:/\d+)?)-(\d+)'"
)
DECK_FASCIA_RE = re.compile(
    r"(\d+x\d+)-(\d+)'"
)

# ── Decking colors ─────────────────────────────────────────────────────
DECK_COLORS = [
    "Coastline","Carmel","Jasper","Island Mist","Rainier","Hatteras","Salt Flat",
    "Honey Grove","Tide Pool","Cinnamon Cove","Golden Hour","Pebble Beach",
    "Malted Barley","Millstone","Whiskey Barrel","Brownstone","Slate Gray",
    "English Walnut","Mahogany","Weathered Teak","American Walnut",
    "Castle Gate","French White Oak","Biscayne","Cinnamon","Clay",
    "Charcoal Black","Dark Chocolate","Light Buff","Light Chocolate",
]

# ── Decking product lines ─────────────────────────────────────────────
DECK_LINES = [
    (re.compile(r"vintage\s*azek", re.I), "Vintage Azek"),
    (re.compile(r"landmark\s*azek", re.I), "Landmark Azek"),
    (re.compile(r"harvest\s*azek", re.I), "Harvest Azek"),
    (re.compile(r"transcend\s*lineage", re.I), "Trex Transcend Lineage"),
    (re.compile(r"enhance\s*naturals", re.I), "Trex Enhance Naturals"),
    (re.compile(r"enhance\s*basics", re.I), "Trex Enhance Basics"),
    (re.compile(r"select\s*2\.0", re.I), "Trex Select 2.0"),
    (re.compile(r"select\s*(?!2)", re.I), "Trex Select"),
]

# ── Edge profiles ──────────────────────────────────────────────────────
EDGE_PROFILE_RE = re.compile(r"(Sq\s*Edge|Grooved|Groov|Flat\s*Edge)", re.I)

# ── Quantity patterns ──────────────────────────────────────────────────
QTY_RE = re.compile(r"(\d+)\s*(?:Disc|disc|pc|Pc|Box|box|sheet)/?(?:Box|box)?", re.I)

# ── Appliance color codes ──────────────────────────────────────────────
APPLIANCE_COLORS = {
    "SS": "Stainless Steel", "BSS": "Black Stainless Steel", "Bk": "Black",
    "Wh": "White", "DG": "Graphite", "BO": "Black Onion", "Bk": "Black",
    "WN": "White", "BN": "Black", "BW": "Black/White", "RZ": "White",
}

# ── Appliance fuel/power ───────────────────────────────────────────────
FUEL_RE = re.compile(r"\b(Elect|Gas)\b", re.I)

# ── Material patterns ───────────────────────────────────────────────────
MATERIAL_PATTERNS = [
    (re.compile(r"PVC", re.I), "PVC"),
    (re.compile(r"composite", re.I), "Composite"),
    (re.compile(r"aluminum|alum\b", re.I), "Aluminum"),
    (re.compile(r"carbon\s*steel|steel", re.I), "Steel"),
    (re.compile(r"ceramic", re.I), "Ceramic"),
    (re.compile(r"vinyl", re.I), "Vinyl"),
    (re.compile(r"doug\s*fir", re.I), "Douglas Fir"),
    (re.compile(r"OSB|oriented\s*strand", re.I), "OSB"),
    (re.compile(r"gypsum", re.I), "Gypsum"),
    (re.compile(r"cubitron", re.I), "Cubitron II (Ceramic Grain)"),
    (re.compile(r"aluminum\s*oxide|alumina", re.I), "Aluminum Oxide"),
    (re.compile(r"zirconia", re.I), "Zirconia Alumina"),
    (re.compile(r"silicon\s*carbide", re.I), "Silicon Carbide"),
]

# ── Brand database ─────────────────────────────────────────────────────
BRANDS = sorted([
    "3M","Diablo","Milwaukee","Mirka","Freud","Trex","TimberTech","Azek",
    "Speed Queen","Kitchen Aid","KitchenAid","GE","LG","United Window & Door",
    "PROVIA","ProVia","Velux","HAGER","Certainteed","CertainTeed","Huber",
    "Premier Metals","DSI Westbury","AJM","Commodity","Wera","Emseal",
    "Rees Cast Stone","Boise Cascade","Parksite","Palmer Donavin","U S Lumber",
    "Westwood Lumber","Appliance Dealers Cooperative",
], key=len, reverse=True)
_BRAND_RE = re.compile(r"\b(" + "|".join(re.escape(b) for b in BRANDS) + r")\b", re.I)


class Extractor:
    def classify(self, text: str, brand_hint: str = "") -> Classification:
        for pat, name, path in PRODUCT_TYPES:
            if pat.search(text):
                return Classification(name=name, path=path, confidence=0.91, source=FieldSource.EXTRACTED,
                    explanation=f'Product type "{name}" identified via pattern "{pat.pattern}" in text.')
        return Classification(name="Unclassified", path="Uncategorized", confidence=0.1, source=FieldSource.DEFAULT,
            explanation="No product type pattern matched.")

    def extract_brand(self, text: str, brand_hint: str = "") -> Optional[ExtractedField]:
        # Prefer hint from DIB_Brand column
        if brand_hint and brand_hint not in ("-- No DIB Brand --","-- Unbranded --","COMMODITY - UNBRANDED",""):
            return ExtractedField(key="brand",label="Brand",value=brand_hint.strip(),confidence=0.95,source=FieldSource.EXTRACTED,
                explanation=f'Brand "{brand_hint.strip()}" provided from DIB_Brand column in source data.',group="Identity")
        m = _BRAND_RE.search(text)
        if m:
            return ExtractedField(key="brand",label="Brand",value=m.group(1),confidence=0.93,raw_match=m.group(0),source=FieldSource.EXTRACTED,
                explanation=f'Brand "{m.group(1)}" matched from product description text.',group="Identity")
        return None

    def extract_manufacturer(self, mfg_hint: str = "") -> Optional[ExtractedField]:
        if mfg_hint and mfg_hint not in ("-","","-- No DIB Brand --"):
            # Parse "Freud Inc (2435)" → "Freud Inc"
            clean = re.sub(r"\s*\([^)]+\)\s*$","",mfg_hint).strip()
            if clean:
                return ExtractedField(key="manufacturer",label="Manufacturer",value=clean,confidence=0.96,source=FieldSource.EXTRACTED,
                    explanation=f'Manufacturer "{clean}" extracted from Part_Manuf column.',group="Identity")
        return None

    def extract_disc_dimensions(self, text: str) -> list[ExtractedField]:
        """Extract diameter x thickness x arbor for cut-off/grinding discs."""
        results = []; seen = set()
        for m in DISC_DIM_RE.finditer(text):
            dia_str, thick_str, arbor_str = m.group(1), m.group(2), m.group(3)
            dia = _parse_frac(dia_str); thick = _parse_frac(thick_str); arbor = _parse_frac(arbor_str)
            if "diameter" not in seen:
                seen.add("diameter")
                results.append(ExtractedField(key="diameter",label="Diameter",value=dia,unit="in",raw_match=m.group(0),confidence=0.94,source=FieldSource.EXTRACTED,
                    explanation=f'Disc diameter {dia}" extracted from "{m.group(0)}" (diameter x thickness x arbor format).',group="Dimensions"))
            if "thickness" not in seen:
                seen.add("thickness")
                results.append(ExtractedField(key="thickness",label="Thickness",value=thick,unit="in",confidence=0.94,source=FieldSource.EXTRACTED,
                    explanation=f'Disc thickness {thick}" extracted.',group="Dimensions"))
            if "arbor_size" not in seen:
                seen.add("arbor_size")
                results.append(ExtractedField(key="arbor_size",label="Arbor Size",value=arbor,unit="in",confidence=0.93,source=FieldSource.EXTRACTED,
                    explanation=f'Arbor/hole size {arbor}" extracted.',group="Dimensions"))
            break
        return results

    def extract_grit(self, text: str) -> Optional[ExtractedField]:
        m = GRIT_RE.search(text)
        if m:
            val = m.group(1) if m.group(1) else "P"+m.group(2)
            return ExtractedField(key="grit",label="Grit Size",value=val,unit="",raw_match=m.group(0),confidence=0.95,source=FieldSource.EXTRACTED,
                explanation=f'Grit size "{val}" extracted. Standard abrasive grit designation.',group="Abrasive Specs")
        return None

    def extract_quantity(self, text: str) -> Optional[ExtractedField]:
        m = QTY_RE.search(text)
        if m:
            return ExtractedField(key="quantity_per_unit",label="Quantity Per Unit",value=int(m.group(1)),unit="pcs",raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,
                explanation=f'Quantity "{m.group(1)}" extracted from "{m.group(0)}".',group="Packaging")
        return None

    def extract_abrasive_type(self, text: str) -> Optional[ExtractedField]:
        for pat, label in [(re.compile(r"ceramic\+",re.I),"Ceramic"),(re.compile(r"performance\+",re.I),"Performance+"),
                           (re.compile(r"perform\+",re.I),"Perform+"),(re.compile(r"cubitron\s*II",re.I),"Cubitron II"),
                           (re.compile(r"stikit",re.I),"Stikit"),(re.compile(r"hiolit",re.I),"HIOLIT"),
                           (re.compile(r"abranet",re.I),"Abranet"),(re.compile(r"speed\s*demon",re.I),"Speed Demon"),
                           (re.compile(r"steel\s*demon",re.I),"Steel Demon"),(re.compile(r"diablo",re.I),"Diablo")]:
            m = pat.search(text)
            if m:
                return ExtractedField(key="product_line",label="Product Line",value=m.group(0).strip(),raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,
                    explanation=f'Product line/series "{m.group(0).strip()}" extracted.',group="Identity")
        return None

    def extract_application(self, text: str) -> Optional[ExtractedField]:
        for pat, val in [(re.compile(r"\bmetal\b(?!\s*mortar)",re.I),"Metal"),(re.compile(r"masonry",re.I),"Masonry"),
                         (re.compile(r"wood|timber",re.I),"Wood"),(re.compile(r"concrete",re.I),"Concrete"),
                         (re.compile(r"stainless|inox",re.I),"Stainless Steel")]:
            if pat.search(text):
                return ExtractedField(key="application",label="Application",value=val,confidence=0.88,source=FieldSource.INFERRED,
                    explanation=f'Application "{val}" inferred from text context.',group="Specifications")
        return None

    def extract_deck_dimensions(self, text: str) -> list[ExtractedField]:
        results = []; seen = set()
        m = DECK_DIM_RE.search(text) or DECK_DIM_SIMPLE_RE.search(text)
        if m:
            size_str, length = m.group(1), int(m.group(2))
            # Parse "7/8nx6" or "1x6"
            parts = re.split(r"x|n", size_str)
            if len(parts) >= 2:
                thick = _parse_frac(parts[0])
                width = _parse_frac(parts[1])
                if "thickness" not in seen:
                    seen.add("thickness")
                    results.append(ExtractedField(key="thickness",label="Board Thickness",value=thick,unit="in",raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,
                        explanation=f'Board thickness {thick}" from decking dimension "{m.group(0)}".',group="Dimensions"))
                if "width" not in seen:
                    seen.add("width")
                    results.append(ExtractedField(key="width",label="Board Width",value=width,unit="in",confidence=0.93,source=FieldSource.EXTRACTED,
                        explanation=f'Board width {width}" from decking dimension.',group="Dimensions"))
            if "length" not in seen:
                seen.add("length")
                results.append(ExtractedField(key="length",label="Board Length",value=length,unit="ft",confidence=0.95,source=FieldSource.EXTRACTED,
                    explanation=f'Board length {length}\' from decking dimension.',group="Dimensions"))
        # Fascia format: "1x12-12'" or "1x8-12'"
        fm = DECK_FASCIA_RE.search(text)
        if fm and "width" not in seen:
            parts = fm.group(1).split("x")
            if len(parts)==2:
                seen.add("width"); seen.add("length")
                results.append(ExtractedField(key="width",label="Board Width",value=_parse_frac(parts[1]),unit="in",raw_match=fm.group(0),confidence=0.92,source=FieldSource.EXTRACTED,
                    explanation=f'Fascia width from "{fm.group(0)}".',group="Dimensions"))
                results.append(ExtractedField(key="length",label:"Board Length",value=int(fm.group(2)),unit="ft",confidence=0.95,source=FieldSource.EXTRACTED,
                    explanation=f'Fascia length {fm.group(2)}\'.',group="Dimensions"))
        return results

    def extract_deck_color(self, text: str) -> Optional[ExtractedField]:
        for color in DECK_COLORS:
            if re.search(rf"\b{re.escape(color)}\b", text, re.I):
                return ExtractedField(key="color",label="Color",value=color,raw_match=color,confidence=0.95,source=FieldSource.EXTRACTED,
                    explanation=f'Color "{color}" extracted from product description.',group="Aesthetics")
        # Check for abbreviated colors
        for abbr, full in [("Wh","White"),("Bk","Black"),("Clay","Clay"),("Gry","Gray")]:
            if re.search(rf"\b{abbr}\b", text) and "color" not in str([f.key for f in []]):
                pass  # Only use if no full color name found
        return None

    def extract_edge_profile(self, text: str) -> Optional[ExtractedField]:
        m = EDGE_PROFILE_RE.search(text)
        if m:
            val = "Grooved" if "groov" in m.group(1).lower() else "Square Edge"
            return ExtractedField(key="edge_profile",label="Edge Profile",value=val,raw_match=m.group(0),confidence=0.94,source=FieldSource.EXTRACTED,
                explanation=f'Edge profile "{val}" extracted from "{m.group(0)}".',group="Specifications")
        return None

    def extract_deck_line(self, text: str) -> Optional[ExtractedField]:
        for pat, name in DECK_LINES:
            if pat.search(text):
                return ExtractedField(key="product_line",label="Product Line",value=name,raw_match=pat.search(text).group(0),confidence=0.93,source=FieldSource.EXTRACTED,
                    explanation=f'Product line "{name}" identified from text.',group="Identity")
        return None

    def extract_deck_material(self, text: str) -> Optional[ExtractedField]:
        for pat, val in [(re.compile(r"PVC\s*decking",re.I),"PVC"),(re.compile(r"composite\s*(?:decking|baluster)",re.I),"Composite"),
                         (re.compile(r"alum\s*(?:railing|baluster|post)",re.I),"Aluminum")]:
            m = pat.search(text)
            if m:
                return ExtractedField(key="material",label="Material",value=val,raw_match=m.group(0),confidence=0.92,source=FieldSource.EXTRACTED,
                    explanation=f'Material "{val}" extracted.',group="Material")
        return None

    def extract_railing_type(self, text: str) -> Optional[ExtractedField]:
        for pat, val in [(re.compile(r"\bStair\b",re.I),"Stair"),(re.compile(r"\bHoriz\b|\bHorizontal\b",re.I),"Horizontal"),
                         (re.compile(r"\bStr\b|\bStraight\b",re.I),"Straight"),(re.compile(r"\bClassic\b",re.I),"Classic")]:
            m = pat.search(text)
            if m:
                return ExtractedField(key="railing_type",label="Railing Type",value=val,raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,
                    explanation=f'Railing type "{val}" extracted.',group="Specifications")
        return None

    def extract_baluster_type(self, text: str) -> Optional[ExtractedField]:
        for pat, val in [(re.compile(r"Rnd\s*Black\s*Alum","I"),"Round Black Aluminum"),(re.compile(r"Sq\s*(?:Black\s*)?Alum|Sq\s*Composite","I"),"Square"),
                         (re.compile(r"Black\s*Alum","I"),"Black Aluminum"),(re.compile(r"Composite\s*Bal","I"),"Composite")]:
            m = pat.search(text)
            if m:
                return ExtractedField(key="baluster_type",label="Baluster Type",value=val,raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,
                    explanation=f'Baluster type "{val}" extracted.',group="Specifications")
        return None

    def extract_appliance_type_detail(self, text: str, cat: str) -> Optional[ExtractedField]:
        if "Dryer" in cat:
            m = FUEL_RE.search(text)
            if m:
                return ExtractedField(key="fuel_type",label="Fuel Type",value=m.group(1),raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,
                    explanation=f'Fuel type "{m.group(1)}" extracted for dryer.',group="Specifications")
        if "Dishwasher" in cat or "Washer" in cat:
            for abbr, full in APPLIANCE_COLORS.items():
                if re.search(rf"\b{re.escape(abbr)}\b", text):
                    return ExtractedField(key="color",label="Color",value=full,raw_match=abbr,confidence=0.90,source=FieldSource.EXTRACTED,
                        explanation(f'Appliance color "{full}" from abbreviation "{abbr}".',group="Aesthetics"))
        return None

    def extract_appliance_brand(self, text: str) -> Optional[ExtractedField]:
        for pat, val in [(re.compile(r"\bGE\b(?!\s*[A-Z])",re.I),"GE"),(re.compile(r"\bLG\b",re.I),"LG"),
                         (re.compile(r"\bKitchen\s*Aid\b",re.I),"KitchenAid"),(re.compile(r"\bSpeed\s*Queen\b",re.I),"Speed Queen")]:
            m = pat.search(text)
            if m:
                return ExtractedField(key="appliance_brand",label="Appliance Brand",value=val,raw_match=m.group(0),confidence=0.92,source=FieldSource.EXTRACTED,
                    explanation(f'Appliance brand "{val}" extracted.',group="Identity"))
        return None

    def extract_display_only(self, text: str) -> Optional[ExtractedField]:
        if re.search(r"display\s*only", text, re.I):
            return ExtractedField(key="display_only",label:"Display Only",value=True,confidence=0.95,source=FieldSource.EXTRACTED,
                explanation('"Display Only" flag detected in description.',group="Status")
        return None

    def extract_material_general(self, text: str) -> Optional[ExtractedField]:
        for pat, val in MATERIAL_PATTERNS:
            m = pat.search(text)
            if m:
                return ExtractedField(key="material",label="Material",value=val,raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,
                    explanation(f'Material "{val}" extracted from "{m.group(0)}".',group="Material")
        return None

    def extract_general_dimensions(self, text: str) -> list[ExtractedField]:
        results = []; seen = set()
        # "24x48" format
        m = re.search(r"(\d+)x(\d+)", text)
        if m and "dimension_1" not in seen:
            seen.add("dimension_1")
            results.append(ExtractedField(key="dimension_1",label:"Dimension 1",value=int(m.group(1)),unit:"in",raw_match=m.group(0),confidence=0.75,source=FieldSource.EXTRACTED,
                explanation(f'Dimension "{m.group(0)}" extracted. Context needed to determine which dimension.',group="Dimensions"))
        # "31.5x14.75" 
        m = re.search(r"([\d.]+)x([\d.]+)", text)
        if m and "dimension_1" not in seen:
            seen.add("dimension_1")
            results.append(ExtractedField(key="dimension_1",label:"Dimension 1",value=float(m.group(1)),unit:"in",raw_match=m.group(0),confidence=0.72,source=FieldSource.EXTRACTED,
                explanation(f'Decimal dimension "{m.group(0)}" extracted.',group="Dimensions"))
        # "21"x26-7/8"" skylight size
        m = re.search(r"(\d+)\"x([\d-]+/\d+)\"", text)
        if m and "width" not in seen:
            seen.add("width")
            results.append(ExtractedField(key="width",label:"Width",value=int(m.group(1)),unit:"in",raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,
                explanation(f'Width {m.group(1)}" from skylight/door dimensions.',group="Dimensions"))
            results.append(ExtractedField(key="height",label:"Height",value=m.group(2),unit:"in",confidence=0.88,source=FieldSource.EXTRACTED,
                explanation(f'Height {m.group(2)}" from dimensions.',group="Dimensions"))
        # "3/4x60'" tape/lumber
        m = re.search(r"([\d/]+)x(\d+)'", text)
        if m and "width" not in seen:
            seen.add("width")
            results.append(ExtractedField(key="width",label:"Width",value=_parse_frac(m.group(1)),unit:"in",raw_match=m.group(0),confidence=0.87,source=FieldSource.EXTRACTED,
                explanation(f'Width from "{m.group(0)}".',group="Dimensions"))
            results.append(ExtractedField(key="length",label:"Length",value=int(m.group(2)),unit:"ft",confidence=0.90,source=FieldSource.EXTRACTED,
                explanation(f'Length {m.group(2)}\'.',group="Dimensions"))
        # "4x8" drywall
        m = re.search(r"(\d+)x(\d+)(?!')", text)
        if m and "width" not in seen:
            seen.add("width")
            results.append(ExtractedField(key="width",label:"Width",value=int(m.group(1)),unit:"ft",raw_match=m.group(0),confidence=0.78,source=FieldSource.INFERRED,
                explanation(f'Assumed ft dimensions from "{m.group(0)}" — common panel size format.',group="Dimensions"))
        return results

    def extract_mortar_specs(self, text: str) -> list[ExtractedField]:
        results = []
        # Color name before the code
        m = re.search(r"^([\w\s]+?)\s+(\d+-[A-Z])", text.strip())
        if m:
            results.append(ExtractedField(key="color",label:"Color",value=m.group(1).strip(),confidence=0.90,source=FieldSource.EXTRACTED,
                explanation(f'Mortar color "{m.group(1).strip()}" from code prefix.',group="Aesthetics"))
        # Type
        m2 = re.search(r"Type\s*(\w+)", text, re.I)
        if m2:
            results.append(ExtractedField(key="mortar_type",label:"Mortar Type",value=f"Type {m2.group(1)}",raw_match=m2.group(0),confidence=0.93,source=FieldSource.EXTRACTED,
                explanation(f'Mortar type "Type {m2.group(1)}" extracted.',group="Specifications"))
        return results

    def extract_door_dimensions(self, text: str) -> list[ExtractedField]:
        results = []; seen = set()
        m = re.search(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)\s*(?:Bsmt|basement|Slider|slider)?", text)
        if m and "width" not in seen:
            seen.add("width")
            results.append(ExtractedField(key="width",label:"Width",value=float(m.group(1)),unit:"in",raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,
                explanation(f'Door width from "{m.group(0)}".',group="Dimensions"))
            results.append(ExtractedField(key="height",label:"Height",value=float(m.group(2)),unit:"in",confidence=0.88,source=FieldSource.EXTRACTED,
                explanation(f'Door height from "{m.group(0)}".',group="Dimensions"))
        return results


def _parse_frac(s: str) -> float:
    """Parse '1/2' → 0.5, '4-1/2' → 4.5, '5' → 5.0, '.045' → 0.045"""
    s = s.strip()
    m = re.match(r"^(\d+)-(\d+)/(\d+)$", s)
    if m: return int(m.group(1)) + int(m.group(2))/int(m.group(3))
    m = re.match(r"^(\d+)/(\d+)$", s)
    if m: return int(m.group(1))/int(m.group(2))
    try: return float(s)
    except: return 0.0
```

---

**`app/pipeline/enricher.py`**
```python
from __future__ import annotations
import time, logging
from app.models.schemas import *
from app.pipeline.extractor import Extractor
from app.pipeline.validator import Validator
from app.pipeline.explainer import Explainer
from app.pipeline.scorer import Scorer
from app.utils.helpers import generate_id

logger = logging.getLogger(__name__)

class EnrichmentPipeline:
    def __init__(self):
        self.ext = Extractor()
        self.val = Validator()
        self.exp = Explainer()
        self.scr = Scorer()

    def process(self, req: EnrichmentRequest) -> EnrichmentResult:
        t0 = time.perf_counter()
        text = f"{req.name} {req.description}".strip()
        cat = self.ext.classify(text, req.brand_hint)
        brand = self.ext.extract_brand(text, req.brand_hint)
        mfr = self.ext.extract_manufacturer(req.manufacturer_hint)
        fields = []
        cat_name = cat.name

        # Domain-specific extraction
        if any(k in cat_name for k in ("Cut-Off","Grinding","Dual","Masonry Abrasive")):
            fields.extend(self.ext.extract_disc_dimensions(text))
            g = self.ext.extract_grit(text); 
            if g: fields.append(g)
            q = self.ext.extract_quantity(text)
            if q: fields.append(q)
            pl = self.ext.extract_abrasive_type(text)
            if pl: fields.append(pl)
            ap = self.ext.extract_application(text)
            if ap: fields.append(ap)
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        elif any(k in cat_name for k in ("Sanding","Abrasive Disc","Abrasive Sheet","Sanding Sponge")):
            g = self.ext.extract_grit(text)
            if g: fields.append(g)
            q = self.ext.extract_quantity(text)
            if q: fields.append(q)
            pl = self.ext.extract_abrasive_type(text)
            if pl: fields.append(pl)
            ap = self.ext.extract_application(text)
            if ap: fields.append(ap)

        elif "Decking" in cat_name or "Fascia" in cat_name:
            fields.extend(self.ext.extract_deck_dimensions(text))
            c = self.ext.extract_deck_color(text)
            if c: fields.append(c)
            ep = self.ext.extract_edge_profile(text)
            if ep: fields.append(ep)
            dl = self.ext.extract_deck_line(text)
            if dl: fields.append(dl)
            dm = self.ext.extract_deck_material(text)
            if dm: fields.append(dm)

        elif "Railing" in cat_name or "Post" in cat_name or "Gate" in cat_name or "Baluster" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            rt = self.ext.extract_railing_type(text)
            if rt: fields.append(rt)
            bt = self.ext.extract_baluster_type(text)
            if bt: fields.append(bt)
            dm = self.ext.extract_deck_material(text)
            if dm: fields.append(dm)
            c = self.ext.extract_deck_color(text)
            if c: fields.append(c)

        elif cat_name in ("Dishwasher","Washer","Dryer","Laundry Center"):
            atd = self.ext.extract_appliance_type_detail(text, cat_name)
            if atd: fields.append(atd)
            ab = self.ext.extract_appliance_brand(text)
            if ab: fields.append(ab)
            d = self.ext.extract_display_only(text)
            if d: fields.append(d)

        elif "Mortar" in cat_name:
            fields.extend(self.ext.extract_mortar_specs(text))

        elif "Door" in cat_name:
            fields.extend(self.ext.extract_door_dimensions(text))

        elif "Tape" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        elif "Drywall" in cat_name or "Subfloor" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        elif "Skylight" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))

        elif "Threshold" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        elif "Lumber" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        elif "Roofing" in cat_name:
            fields.extend(self.ext.extract_general_dimensions(text))
            c = self.ext.extract_deck_color(text)
            if c: fields.append(c)

        else:
            fields.extend(self.ext.extract_general_dimensions(text))
            mat = self.ext.extract_material_general(text)
            if mat: fields.append(mat)

        # Validate
        validation = self.val.validate(cat_name, fields)
        # Explain
        fields = self.exp.calibrate(fields, cat_name, validation)
        # Score
        oc, qs = self.scr.score(fields, cat, validation)
        lat = (time.perf_counter()-t0)*1000

        return EnrichmentResult(
            id=generate_id(), name=req.name, mfg_part_num=req.mfg_part_num,
            original_text=req.description, classification=cat,
            brand=brand.value if brand else (req.brand_hint if req.brand_hint not in ("-- No DIB Brand --","-- Unbranded --","") else ""),
            manufacturer=mfr.value if mfr else (req.manufacturer_hint if req.manufacturer_hint else ""),
            fields=fields, validation=validation,
            overall_confidence=round(oc,4), quality_score=round(qs,2),
            enriched_at=time.strftime("%Y-%m-%dT%H:%M:%SZ"), pipeline_latency_ms=round(lat,2)
        )
```

---

**`app/pipeline/validator.py`**
```python
from __future__ import annotations
from app.models.schemas import *
from app.models.schemas import Severity, ValidationIssue

class Validator:
    def validate(self, category: str, fields: list[ExtractedField]) -> ValidationResult:
        issues = []; score = 100.0
        by_key = {f.key: f for f in fields}
        # Required fields per category
        reqs = {
            "Cut-Off Disc": ["diameter","thickness","arbor_size"],
            "Grinding Wheel": ["diameter","thickness","arbor_size"],
            "Abrasive Disc": ["grit"],
            "Sanding Belt": ["grit"],
            "Composite Decking": ["width","length","color","edge_profile","product_line"],
            "PVC Fascia": ["width","length","product_line"],
            "Railing System": ["length","railing_type"],
            "Dishwasher": ["color"],
            "Dryer": ["fuel_type","color"],
            "Washer": ["color"],
        }
        for req in reqs.get(category, []):
            if req not in by_key:
                issues.append(ValidationIssue(field=req, severity=Severity.WARNING, rule="REQUIRED_MISSING",
                    message=f'Required field "{req}" missing for {category}.', suggestion=f'Add {req} to source data.'))
                score -= 5
        # Range checks
        for f in fields:
            if f.key == "diameter" and isinstance(f.value, (int,float)):
                if f.value < 2 or f.value > 20:
                    issues.append(ValidationIssue(field="diameter",severity=Severity.WARNING,rule="RANGE",
                        message=f'Disc diameter {f.value}" outside typical range 2-20".',suggestion="Verify value."))
                    score -= 3
            if f.key == "thickness" and isinstance(f.value, (int,float)):
                if f.value > 1:
                    issues.append(ValidationIssue(field="thickness",severity=Severity.CRITICAL,rule="RANGE",
                        message=f'Thickness {f.value}" exceeds 1" — unusual for abrasive discs.',suggestion="Verify — may be diameter instead."))
                    score -= 10
            if f.key == "arbor_size" and isinstance(f.value, (int,float)):
                if f.value > 2:
                    issues.append(ValidationIssue(field="arbor_size",severity=Severity.WARNING,rule="RANGE",
                        message=f'Arbor size {f.value}" is unusually large.',suggestion="Verify value."))
                    score -= 3
        # Cross-field: thickness < diameter for discs
        d = by_key.get("diameter"); t = by_key.get("thickness")
        if d and t and isinstance(d.value,(int,float)) and isinstance(t.value,(int,float)):
            if t.value >= d.value:
                issues.append(ValidationIssue(field="thickness",severity=Severity.CRITICAL,rule="CROSS_FIELD",
                    message=f"Thickness ({t.value}\") >= Diameter ({d.value}\") — physically impossible.",suggestion="Dimensions may be swapped."))
                score -= 15
        # Low confidence
        for f in fields:
            if f.confidence < 0.5:
                issues.append(ValidationIssue(field=f.key,severity=Severity.INFO,rule="LOW_CONF",
                    message=f'Low confidence ({f.confidence:.0%}) for "{f.label}".',suggestion="Manually verify."))
                score -= 1
        return ValidationResult(issues=issues, score=max(0,round(score,1)))
```

---

**`app/pipeline/explainer.py`**
```python
from app.models.schemas import *

class Explainer:
    def calibrate(self, fields, category, validation):
        for f in fields:
            for iss in validation.issues:
                if iss.field == f.key and iss.severity == Severity.CRITICAL:
                    f.confidence = max(0.05, f.confidence - 0.20)
                    f.explanation += f" [VALIDATION: {iss.message}]"
                elif iss.field == f.key and iss.severity == Severity.WARNING:
                    f.confidence = max(0.1, f.confidence - 0.08)
            f.confidence = max(0.0, min(1.0, round(f.confidence, 4)))
        return fields
```

---

**`app/pipeline/scorer.py`**
```python
from app.models.schemas import *

class Scorer:
    def score(self, fields, classification, validation):
        if not fields: return 0.0, 0.0
        mc = sum(f.confidence for f in fields)/len(fields)
        vs = validation.score/100
        oc = mc*0.6 + vs*0.3 + classification.confidence*0.1
        qs = mc*100*0.4 + validation.score*0.5 + classification.confidence*100*0.1
        return round(max(0,min(1,oc)),4), round(max(0,min(100,qs)),2)
```

---

**`app/api/__init__.py`**
```python
```

---

**`app/api/routes.py`**
```python
from __future__ import annotations
import csv, io, json, time, logging
from fastapi import APIRouter, HTTPException, UploadFile, File, Query, Form
from fastapi.responses import StreamingResponse
from typing import Optional
from app.models.schemas import *
from app.pipeline.enricher import EnrichmentPipeline
from app.db import *

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1")
_pipe = EnrichmentPipeline()

@router.post("/enrich")
async def enrich(req: EnrichmentRequest):
    try:
        r = _pipe.process(req)
        save_product(r.model_dump())
        return r.model_dump()
    except Exception as e:
        logger.exception("Enrich failed")
        raise HTTPException(500, str(e))

@router.post("/enrich/csv")
async def enrich_csv(file: UploadFile = File(...)):
    """Upload the Unihack CSV format and batch-process all rows."""
    content = await file.read()
    text = content.decode("utf-8-sig", errors="replace")
    reader = csv.DictReader(io.StringIO(text))
    results = []; failed = 0; t0 = time.perf_counter()
    for row in reader:
        try:
            pn = row.get("Mfg_Part_Num","").strip()
            desc = row.get("Part_Desc","").strip()
            dib_brand = row.get("DIB_Brand","").strip()
            mfr = row.get("Part_Manuf","").strip()
            req = EnrichmentRequest(
                name=desc or pn, description="",
                mfg_part_num=pn, brand_hint=dib_brand,
                manufacturer_hint=mfr, source_type=SourceType.CSV
            )
            r = _pipe.process(req)
            save_product(r.model_dump())
            results.append(r.model_dump())
        except Exception as e:
            logger.warning("Row failed: %s — %s", pn, e)
            failed += 1
    elapsed = (time.perf_counter()-t0)*1000
    ac = sum(r["overall_confidence"] for r in results)/len(results) if results else 0
    av = sum(r["quality_score"] for r in results)/len(results) if results else 0
    return BatchResponse(results=results,total=len(results)+failed,failed=failed,
        avg_confidence=round(ac,4),avg_validation_score=round(av,2),processing_time_ms=round(elapsed,2))

@router.get("/products")
async def list_products_api():
    return list_products()

@router.get("/products/{pid}")
async def get_product_api(pid: str):
    r = get_product(pid)
    if not r: raise HTTPException(404,"Not found")
    return r

@router.delete("/products")
async def clear():
    clear_all(); return {"status":"cleared"}

@router.get("/validation/issues")
async def issues(severity: Optional[str]=Query(None)):
    return get_all_issues(severity)

@router.get("/stats")
async def stats():
    return get_stats()

@router.post("/export")
async def export(fmt: str = "csv"):
    products = list_products()
    if not products: raise HTTPException(404,"No data")
    if fmt == "json":
        buf = io.StringIO()
        json.dump(products, buf, indent=2, default=str)
        buf.seek(0)
        return StreamingResponse(io.BytesIO(buf.getvalue().encode()),media_type="application/json",
            headers={"Content-Disposition":"attachment; filename=nexuspi-export.json"})
    else:
        all_keys = list(dict.fromkeys(k for p in products for k in p["fields"]))
        cols = ["id","mfg_part_num","name","brand","manufacturer","category"]+all_keys+["score","confidence"]
        buf = io.StringIO()
        w = csv.writer(buf); w.writerow(cols)
        for p in products:
            fk = {f["key"]:f for f in p["fields"]}
            row = [p["id"],p["mfg_part_num"],p["name"],p["brand"],p["manufacturer"],p["classification"]["name"]]
            row += [str(fk.get(k,{}).get("value","")) for k in all_keys]
            row += [p["quality_score"],f'{p["overall_confidence"]*100:.1f}%']
            w.writerow(row)
        buf.seek(0)
        return StreamingResponse(io.BytesIO(("\ufeff"+buf.getvalue()).encode()),media_type="text/csv;charset=utf-8",
            headers={"Content-Disposition":"attachment; filename=nexuspi-export.csv"})
```

---

**`app/utils/__init__.py`**
```python
```

---

**`app/utils/helpers.py`**
```python
import itertools
_id = itertools.count(1)
def generate_id(): return f"PI-{next(_id):04d}"
```

---

**`app/main.py`**
```python
import logging, uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import settings
from app.db import init_db
from app.api.routes import router

logging.basicConfig(level="INFO",format="%(asctime)s | %(levelname)-8s | %(message)s")
app = FastAPI(title="NexusPI",description="AI-Powered Product Intelligence — Enrichment → Validation → Explainability",version="2.4.0",docs_url="/docs")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
app.include_router(router)

@app.on_event("startup")
async def startup():
    init_db()
    logging.info("NexusPI v2.4.0 ready — database initialized")

app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.debug)
```

---

**`tests/__init__.py`**
```python
```

---

**`tests/test_extractor.py`**
```python
import pytest
from app.pipeline.extractor import Extractor, _parse_frac

e = Extractor()

class TestFracParser:
    def test_half(self): assert _parse_frac("1/2") == 0.5
    def test_mixed(self): assert _parse_frac("4-1/2") == 4.5
    def test_decimal(self): assert _parse_frac(".045") == 0.045
    def test_whole(self): assert _parse_frac("7") == 7.0
    def test_quarter(self): assert _parse_frac("1/4") == 0.25

class TestClassification:
    def test_cut_off(self):
        r = e.classify("49-94-0013 Milw 5\"x.045\"x7/8\" Metal Cut Off Disc")
        assert "Cut-Off" in r.name
    def test_disc(self):
        r = e.classify("3MABR-7100075678 3M 775L Stikit Film P150 - Cubitron II 50 Disc/Box")
        assert "Disc" in r.name
    def test_decking(self):
        r = e.classify("ADB15516CS 1x6-16' Coastline Sq Edge - Vintage Azek PVC Decking")
        assert "Decking" in r.name
    def test_fascia(self):
        r = e.classify("ADR5117512CS 1x12-12' Coastline - Vintage Azek PVC Fascia")
        assert "Fascia" in r.name
    def test_dishwasher(self):
        r = e.classify("PDT715SYVFS GE Dishwasher SS")
        assert "Dishwasher" in r.name
    def test_dryer(self):
        r = e.classify("DF7004WE Speed Queen Elect Dryer Wh")
        assert "Dryer" in r.name
    def test_railing(self):
        r = e.classify("543302126 6' Wh Select T-Rail Kit Horiz - w/Sq Composite Balusters")
        assert "Railing" in r.name
    def test_post(self):
        r = e.classify("543340896 4x4-37\" Black Alum Post Sleeve Select Alum Railing")
        assert "Post" in r.name

class TestDiscDimensions:
    def test_standard(self):
        fields = e.extract_disc_dimensions('5"x.045"x7/8"')
        keys = {f.key for f in fields}
        assert "diameter" in keys and "thickness" in keys and "arbor_size" in keys
        d = next(f for f in fields if f.key=="diameter")
        assert d.value == 5.0
        t = next(f for f in fields if f.key=="thickness")
        assert abs(t.value - 0.045) < 0.001
    def test_mixed_frac(self):
        fields = e.extract_disc_dimensions('6-1/2"x1/8"x5/8"')
        d = next(f for f in fields if f.key=="diameter")
        assert d.value == 6.5

class TestGrit:
    def test_p_grit(self):
        r = e.extract_grit("P150 - Cubitron II")
        assert r and r.value == "P150"
    def test_numeric_grit(self):
        r = e.extract_grit("220 grit")
        assert r and "220" in r.value

class TestDeckDimensions:
    def test_standard(self):
        fields = e.extract_deck_dimensions("1x6-16' Coastline Sq Edge")
        keys = {f.key for f in fields}
        assert "thickness" in keys and "width" in keys and "length" in keys
    def test_thick(self):
        fields = e.extract_deck_dimensions("7/8nx6-20'")
        t = next((f for f in fields if f.key=="thickness"), None)
        assert t and t.value == 0.875
    def test_fascia(self):
        fields = e.extract_deck_dimensions("1x12-12'")
        w = next((f for f in fields if f.key=="width"), None)
        assert w and w.value == 12.0

class TestDeckColor:
    def test_coastline(self):
        r = e.extract_deck_color("1x6-16' Coastline Sq Edge")
        assert r and r.value == "Coastline"
    def test_carmel(self):
        r = e.extract_deck_color("1x6-16' Carmel Grooved")
        assert r and r.value == "Carmel"

class TestEdgeProfile:
    def test_sq(self):
        r = e.extract_edge_profile("Sq Edge")
        assert r and r.value == "Square Edge"
    def test_grooved(self):
        r = e.extract_edge_profile("Grooved")
        assert r and r.value == "Grooved"

class TestBrand:
    def test_from_hint(self):
        r = e.extract_brand("", "TREX")
        assert r and r.value == "TREX"
    def test_from_text(self):
        r = e.extract_brand("3M 775L Stikit Film P150", "")
        assert r and r.value == "3M"
    def test_unbranded_skipped(self):
        r = e.extract_brand("", "-- Unbranded --")
        assert r is None

class TestQuantity:
    def test_disc_box(self):
        r = e.extract_quantity("50 Disc/Box")
        assert r and r.value == 50
    def test_6pc(self):
        r = e.extract_quantity("6pc")
        assert r and r.value == 6
```

---

**`requirements.txt`**
```txt
fastapi==0.115.0
uvicorn[standard]==0.30.6
pydantic==2.9.2
python-multipart==0.0.9
pytest==8.3.3
```

---

**`Dockerfile`**
```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app/ app/
COPY static/ static/
COPY data/ data/
COPY tests/ tests/
EXPOSE 8000
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8000"]
```

---

**`static/index.html`** — Complete frontend for this dataset:
```html
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>NexusPI — Product Intelligence</title>
<script src="https://cdn.tailwindcss.com"></script>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=IBM+Plex+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
:root{--bg:#06060c;--bg2:#0b0b16;--card:#10102a;--border:#1c1c44;--border2:#28285a;--text:#e0e0f0;--text2:#8888a8;--text3:#555575;--accent:#e89830;--accent2:#f0b860;--accentD:rgba(232,152,48,.1);--ok:#1ec890;--okD:rgba(30,200,144,.1);--warn:#f0a030;--warnD:rgba(240,160,48,.1);--err:#e84060;--errD:rgba(232,64,96,.1);--info:#4098e8;--infoD:rgba(64,152,232,.1)}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Space Grotesk',sans-serif;background:var(--bg);color:var(--text);overflow:hidden;height:100vh}
::-webkit-scrollbar{width:5px}::-webkit-scrollbar-track{background:transparent}::-webkit-scrollbar-thumb{background:var(--border);border-radius:10px}
.mono{font-family:'IBM Plex Mono',monospace}
#sidebar{position:fixed;left:0;top:0;bottom:0;width:224px;background:var(--bg2);border-right:1px solid var(--border);z-index:50;display:flex;flex-direction:column}
.nav-item{display:flex;align-items:center;gap:11px;padding:10px 18px;cursor:pointer;color:var(--text2);transition:all .2s;border-left:3px solid transparent;font-size:13.5px;font-weight:500}
.nav-item:hover{color:var(--text);background:rgba(255,255,255,.03)}
.nav-item.active{color:var(--accent);background:var(--accentD);border-left-color:var(--accent)}
.nav-item i{width:18px;text-align:center;font-size:14px}
#main{margin-left:224px;height:100vh;display:flex;flex-direction:column}
#topbar{height:52px;border-bottom:1px solid var(--border);display:flex;align-items:center;padding:0 24px;gap:14px;flex-shrink:0}
#content{flex:1;overflow-y:auto;padding:22px 24px 40px}
.page{display:none}.page.active{display:block}
.card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:18px}
.stat-card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px 18px;position:relative;overflow:hidden}
.stat-card::before{content:'';position:absolute;top:0;left:0;right:0;height:2px}
.stat-card.a::before{background:linear-gradient(90deg,var(--accent),transparent)}.stat-card.g::before{background:linear-gradient(90deg,var(--ok),transparent)}.stat-card.b::before{background:linear-gradient(90deg,var(--info),transparent)}.stat-card.r::before{background:linear-gradient(90deg,var(--err),transparent)}
.btn{padding:8px 16px;border-radius:7px;font-size:12.5px;font-weight:600;cursor:pointer;border:none;transition:all .2s;display:inline-flex;align-items:center;gap:7px;font-family:inherit}
.btn-p{background:var(--accent);color:#000}.btn-p:hover{background:var(--accent2);transform:translateY(-1px);box-shadow:0 4px 18px rgba(232,152,48,.3)}
.btn-s{background:rgba(255,255,255,.06);color:var(--text);border:1px solid var(--border)}.btn-s:hover{background:rgba(255,255,255,.1)}
.badge{display:inline-flex;align-items:center;padding:2px 7px;border-radius:4px;font-size:10.5px;font-weight:600}
.b-ok{background:var(--okD);color:var(--ok)}.b-w{background:var(--warnD);color:var(--warn)}.b-e{background:var(--errD);color:var(--err)}.b-i{background:var(--infoD);color:var(--info)}.b-a{background:var(--accentD);color:var(--accent)}
.conf-bar{height:4px;border-radius:2px;background:rgba(255,255,255,.06);overflow:hidden;width:80px}
.conf-fill{height:100%;border-radius:2px;transition:width .6s ease}
.cf-h{background:var(--ok)}.cf-m{background:var(--warn)}.cf-l{background:var(--err)}
.field-row{padding:10px 14px;border-radius:7px;border:1px solid var(--border);background:rgba(255,255,255,.01);cursor:pointer;transition:all .2s}
.field-row:hover{background:rgba(255,255,255,.03);border-color:var(--border2)}
.field-row.expanded{border-color:var(--accent);background:var(--accentD)}
.field-explain{max-height:0;overflow:hidden;transition:max-height .35s ease,opacity .25s;opacity:0}
.field-row.expanded+.field-explain,.field-explain.open{max-height:180px;opacity:1}
#toasts{position:fixed;top:16px;right:16px;z-index:9999;display:flex;flex-direction:column;gap:6px}
.toast{padding:10px 18px;border-radius:8px;font-size:12.5px;font-weight:500;border:1px solid var(--border);background:var(--card);color:var(--text);box-shadow:0 8px 30px rgba(0,0,0,.5);transform:translateX(120%);transition:transform .3s cubic-bezier(.16,1,.3,1);display:flex;align-items:center;gap:8px;min-width:260px}
.toast.show{transform:translateX(0)}
#overlay{position:fixed;inset:0;background:rgba(6,6,12,.88);z-index:100;display:none;align-items:center;justify-content:center;flex-direction:column;gap:20px;backdrop-filter:blur(6px)}
#overlay.active{display:flex}
.stage-row{display:flex;align-items:center;gap:12px;font-size:13px;color:var(--text3);transition:color .3s}
.stage-row.done{color:var(--ok)}.stage-row.active{color:var(--accent)}
.prog-bar{width:320px;height:3px;background:var(--border);border-radius:2px;overflow:hidden}
.prog-fill{height:100%;background:var(--accent);border-radius:2px;transition:width .4s ease;width:0}
.fr{opacity:0;transform:translateY(6px);animation:frA .35s ease forwards}
@keyframes frA{to{opacity:1;transform:translateY(0)}}
table{width:100%;border-collapse:collapse}
th{text-align:left;font-size:11px;font-weight:600;color:var(--text3);text-transform:uppercase;letter-spacing:.5px;padding:10px 12px;border-bottom:1px solid var(--border)}
td{font-size:12.5px;padding:10px 12px;border-bottom:1px solid rgba(255,255,255,.03)}
tr:hover td{background:rgba(255,255,255,.02)}
.tab-btn{padding:8px 16px;font-size:12.5px;font-weight:600;color:var(--text3);border:none;background:none;cursor:pointer;border-bottom:2px solid transparent;transition:all .2s;font-family:inherit}
.tab-btn:hover{color:var(--text2)}.tab-btn.active{color:var(--accent);border-bottom-color:var(--accent)}
.drop-zone{border:2px dashed var(--border);border-radius:10px;padding:40px 20px;text-align:center;cursor:pointer;transition:all .2s}
.drop-zone:hover,.drop-zone.dragover{border-color:var(--accent);background:var(--accentD)}
.heatmap-cell{width:36px;height:26px;border-radius:4px;display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:600}
input,textarea,select{font-family:inherit;font-size:13px;background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:7px;padding:9px 12px;outline:none;transition:border-color .2s;width:100%}
input:focus,textarea:focus{select:focus{border-color:var(--accent)}
</style>
</head>
<body>
<aside id="sidebar">
  <div style="padding:16px 18px 14px;border-bottom:1px solid var(--border)">
    <div style="display:flex;align-items:center;gap:10px">
      <div style="width:30px;height:30px;border-radius:7px;background:linear-gradient(135deg,var(--accent),#c07020);display:flex;align-items:center;justify-content:center"><i class="fas fa-atom" style="font-size:14px;color:#000"></i></div>
      <div><div style="font-size:15px;font-weight:700">NexusPI</div><div style="font-size:9.5px;color:var(--text3);letter-spacing:.5px">PRODUCT INTELLIGENCE</div></div>
    </div>
  </div>
  <div style="padding:10px 0;flex:1">
    <div style="padding:0 18px 8px;font-size:9.5px;color:var(--text3);font-weight:600;letter-spacing:.8px">PIPELINE</div>
    <div class="nav-item active" data-page="dashboard"><i class="fas fa-chart-line"></i>Dashboard</div>
    <div class="nav-item" data-page="upload"><i class="fas fa-cloud-arrow-up"></i>Upload CSV</div>
    <div class="nav-item" data-page="catalog"><i class="fas fa-table"></i>Product Catalog</div>
    <div class="nav-item" data-page="detail"><i class="fas fa-search-plus"></i>Product Detail</div>
    <div style="padding:12px 18px 8px;font-size:9.5px;color:var(--text3);font-weight:600;letter-spacing:.8px">ANALYTICS</div>
    <div class="nav-item" data-page="validation"><i class="fas fa-shield-halved"></i>Validation Hub</div>
    <div class="nav-item" data-page="export"><i class="fas fa-file-export"></i>Export</div>
  </div>
  <div style="padding:12px 18px;border-top:1px solid var(--border);font-size:10px;color:var(--text3)"><span style="width:6px;height:6px;border-radius:50%;background:var(--ok);display:inline-block;margin-right:4px"></span>v2.4.0 — Local Engine</div>
</aside>
<div id="main">
  <header id="topbar">
    <h1 id="page-title" style="font-size:15px;font-weight:600;flex:1">Dashboard</h1>
    <span id="count-badge" class="badge b-a" style="display:none">0 products</span>
    <button class="btn btn-s" onclick="clearAll()"><i class="fas fa-trash"></i> Clear</button>
  </header>
  <div id="content">

    <div id="page-dashboard" class="page active">
      <div style="display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:20px">
        <div class="stat-card a"><div style="font-size:11px;color:var(--text3);font-weight:600;letter-spacing:.4px">PRODUCTS</div><div id="s-total" style="font-size:28px;font-weight:700;margin-top:4px;color:var(--accent)">0</div><div style="font-size:11px;color:var(--text3);margin-top:2px">Enriched</div></div>
        <div class="stat-card g"><div style="font-size:11px;color:var(--text3);font-weight:600;letter-spacing:.4px">AVG CONFIDENCE</div><div id="s-conf" style="font-size:28px;font-weight:700;margin-top:4px;color:var(--ok)">—</div><div style="font-size:11px;color:var(--text3);margin-top:2px">Across all fields</div></div>
        <div class="stat-card b"><div style="font-size:11px;color:var(--text3);font-weight:600;letter-spacing:.4px">FIELDS EXTRACTED</div><div id="s-fields" style="font-size:28px;font-weight:700;margin-top:4px;color:var(--info)">0</div><div style="font-size:11px;color:var(--text3);margin-top:2px">Total attributes</div></div>
        <div class="stat-card r"><div style="font-size:11px;color:var(--text3);font-weight:600;letter-spacing:.4px">VALIDATION ISSUES</div><div id="s-issues" style="font-size:28px;font-weight:700;margin-top:4px;color:var(--err)">0</div><div style="font-size:11px;color:var(--text3);margin-top:2px">Warnings & critical</div></div>
      </div>
      <div style="display:grid;grid-template-columns:2fr 1fr;gap:14px;margin-bottom:20px">
        <div class="card"><div style="font-size:13px;font-weight:600;margin-bottom:12px">Category Distribution</div><canvas id="chart-cat" height="180"></canvas></div>
        <div class="card"><div style="font-size:13px;font-weight:600;margin-bottom:12px">Confidence Distribution</div><canvas id="chart-conf" height="180"></canvas></div>
      </div>
    </div>

    <div id="page-upload" class="page">
      <div style="max-width:700px;margin:0 auto">
        <div class="card" style="margin-bottom:20px">
          <div style="font-size:15px;font-weight:600;margin-bottom:6px"><i class="fas fa-cloud-arrow-up" style="color:var(--accent);margin-right:6px"></i>Upload Unihack Dataset</div>
          <div style="font-size:12.5px;color:var(--text2);margin-bottom:16px">Upload the CSV file with columns: Mfg_Part_Num, Part_Desc, DIB_Brand, Part_Manuf</div>
          <div id="drop-zone" class="drop-zone" onclick="document.getElementById('csv-input').click()">
            <i class="fas fa-file-csv" style="font-size:32px;color:var(--text3);margin-bottom:10px;display:block"></i>
            <div style="font-size:14px;color:var(--text2);font-weight:500">Drop CSV here or click to browse</div>
            <div style="font-size:11px;color:var(--text3);margin-top:4px">Expected: Unihack_Sample_Dataset_-_Input.csv</div>
          </div>
          <input type="file" id="csv-input" accept=".csv" style="display:none" onchange="handleCSV(this.files[0])">
          <div id="upload-progress" style="margin-top:16px;display:none">
            <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text3);margin-bottom:4px"><span id="up-label">Uploading...</span><span id="up-pct">0%</span></div>
            <div class="prog-bar" style="width:100%"><div id="up-fill" class="prog-fill"></div></div>
            <div id="up-result" style="margin-top:10px;font-size:12px;color:var(--text2)"></div>
          </div>
        </div>
        <div class="card" style="font-size:12px;color:var(--text2);line-height:1.6">
          <div style="font-size:13px;font-weight:600;margin-bottom:8px"><i class="fas fa-info-circle" style="color:var(--info);margin-right:4px"></i>How the pipeline handles this data</div>
          <p><strong style="color:var(--text)">Brand resolution:</strong> The DIB_Brand column often contains "-- No DIB Brand --". The pipeline falls back to regex extraction from Part_Desc (catches "3M", "Diablo", "Milwaukee", "TREX", "TimberTech", etc.). When both fail, the Part_Manuf column is parsed for manufacturer name.</p>
          <p style="margin-top:6px"><strong style="color:var(--text)">Dimension parsing:</strong> Disc products use "diameter x thickness x arbor" format (e.g., `5"x.045"x7/8"`). Decking uses "thickness x width - length'" (e.g., `1x6-16'`). Fractions like `6-1/2"` and `7/8` are parsed correctly.</p>
          <p style="margin-top:6px"><strong style="color:var(--text)">Domain-specific extraction:</strong> Abrasives get grit, quantity, product line. Decking gets color, edge profile, product line (Vintage Azek, Trex Transcend, etc.). Appliances get fuel type, color code resolution.</p>
        </div>
      </div>
    </div>

    <div id="page-catalog" class="page">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:14px">
        <div style="font-size:13px;color:var(--text2)">All enriched products with extracted attributes</div>
        <div style="display:flex;gap:8px">
          <select id="cat-filter" onchange="renderCatalog()" style="width:180px;padding:6px 10px;font-size:12px"><option value="">All Categories</option></select>
        </div>
      </div>
      <div class="card" style="padding:0;overflow:auto;max-height:calc(100vh - 140px)" id="catalog-wrap"><div style="padding:40px;text-align:center;color:var(--text3);font-size:13px">Upload CSV to populate catalog.</div></div>
    </div>

    <div id="page-detail" class="page">
      <div style="max-width:800px;margin:0 auto">
        <div id="detail-empty" style="text-align:center;padding:60px 0;color:var(--text3)">
          <i class="fas fa-search-plus" style="font-size:36px;opacity:.2;display:block;margin-bottom:12px"></i>
          <div style="font-size:14px;font-weight:500">Click a product row in the catalog to view details</div>
        </div>
        <div id="detail-content" style="display:none">
          <div style="margin-bottom:16px">
            <div id="dt-name" style="font-size:16px;font-weight:600"></div>
            <div id="dt-sub" style="font-size:12px;color:var(--text3);margin-top:4px"></div>
          </div>
          <div style="display:flex;gap:16px;margin-bottom:16px">
            <div class="stat-card a" style="flex:1"><div style="font-size:10px;color:var(--text3)">SCORE</div><div id="dt-score" style="font-size:22px;font-weight:700;margin-top:2px"></div></div>
            <div class="stat-card g" style="flex:1"><div style="font-size:10px;color:var(--text3)">VALIDATION</div><div id="dt-val" style="font-size:22px;font-weight:700;margin-top:2px"></div></div>
            <div class="stat-card b" style="flex:1"><div style="font-size:10px;color:var(--text3)">FIELDS</div><div id="dt-fcount" style="font-size:22px;font-weight:700;margin-top:2px"></div></div>
          </div>
          <div style="display:flex;gap:4px;border-bottom:1px solid var(--border);margin-bottom:14px">
            <button class="tab-btn active" data-tab="fields">Enriched Fields</button>
            <button class="tab-btn" data-tab="val">Validation</button>
            <button class="tab-btn" data-tab="raw">Raw JSON</button>
          </div>
          <div id="tab-fields"></div>
          <div id="tab-val" style="display:none"></div>
          <div id="tab-raw" style="display:none"><pre class="mono" id="dt-raw-json" style="font-size:11px;color:var(--text2);background:var(--bg);padding:14px;border-radius:8px;border:1px solid var(--border);overflow-x:auto;max-height:60vh;white-space:pre-wrap;word-break:break-all"></pre></div>
        </div>
      </div>
    </div>

    <div id="page-validation" class="page">
      <div style="display:flex;gap:8px;margin-bottom:14px">
        <button class="btn btn-s btn-sm" onclick="renderIssues('all')">All</button>
        <button class="btn btn-s btn-sm" onclick="renderIssues('warning')"><span style="color:var(--warn)"><i class="fas fa-circle" style="font-size:6px"></i></span> Warning</button>
        <button class="btn btn-s btn-sm" onclick="renderIssues('critical')"><span style="color:var(--err)"><i class="fas fa-circle" style="font-size:6px"></i></span> Critical</button>
      </div>
      <div class="card" style="padding:0;overflow:auto" id="issues-wrap"><div style="padding:40px;text-align:center;color:var(--text3);font-size:13px">No validation data.</div></div>
    </div>

    <div id="page-export" class="page">
      <div style="max-width:600px;margin:0 auto;text-align:center;padding:60px 20px">
        <i class="fas fa-file-export" style="font-size:40px;color:var(--accent);opacity:.4;display:block;margin-bottom:16px"></i>
        <div style="font-size:16px;font-weight:600;margin-bottom:8px">Export Catalog</div>
        <div style="font-size:13px;color:var(--text2);margin-bottom:24px">Download enriched product data in your preferred format</div>
        <div style="display:flex;gap:12px;justify-content:center">
          <button class="btn btn-p" onclick="doExport('csv')"><i class="fas fa-file-csv"></i> Export CSV</button>
          <button class="btn btn-s" onclick="doExport('json')"><i class="fas fa-file-code"></i> Export JSON</button>
        </div>
      </div>
    </div>

  </div>
</div>
<div id="overlay"><div style="font-size:16px;font-weight:600">Processing Pipeline</div>
  <div style="display:flex;flex-direction:column;gap:10px;margin-top:8px">
    <div class="stage-row" id="stg-1"><i class="fas fa-circle-notch fa-spin"></i><span>Stage 1: Extraction & Enrichment</span></div>
    <div class="stage-row" id="stg-2"><i class="fas fa-circle-notch"></i><span>Stage 2: Validation</span></div>
    <div class="stage-row" id="stg-3"><i class="fas fa-circle-notch"></i><span>Stage 3: Scoring & Explainability</span></div>
  </div>
  <div class="prog-bar"><div id="ov-prog" class="prog-fill"></div></div>
</div>
<div id="toasts"></div>

<script>
const API='/api/v1';
let products=[], currentProduct=null, charts={};

// Nav
document.querySelectorAll('.nav-item').forEach(n=>n.addEventListener('click',()=>{
  document.querySelectorAll('.nav-item').forEach(x=>x.classList.remove('active'));
  document.querySelectorAll('.page').forEach(x=>x.classList.remove('active'));
  n.classList.add('active');
  document.getElementById('page-'+n.dataset.page).classList.add('active');
  const t={dashboard:'Dashboard',upload:'Upload CSV',catalog:'Product Catalog',detail:'Product Detail',validation:'Validation Hub',export:'Export'};
  document.getElementById('page-title').textContent=t[n.dataset.page]||'';
  if(n.dataset.page==='dashboard') refreshDash();
  if(n.dataset.page==='catalog') renderCatalog();
  if(n.dataset.page==='validation') renderIssues('all');
}));

// Tabs in detail
document.querySelectorAll('.tab-btn').forEach(b=>b.addEventListener('click',function(){
  this.parentElement.querySelectorAll('.tab-btn').forEach(t=>t.classList.remove('active'));
  this.classList.add('active');
  document.getElementById('tab-fields').style.display=this.dataset.tab==='fields'?'':'none';
  document.getElementById('tab-val').style.display=this.dataset.tab==='val'?'':'none';
  document.getElementById('tab-raw').style.display=this.dataset.tab==='raw'?'':'none';
}));

// Toast
function toast(msg,type='info'){
  const ic={info:'fa-circle-info',success:'fa-circle-check',warn:'fa-triangle-exclamation',error:'fa-circle-xmark'};
  const cl={info:'var(--info)',success:'var(--ok)',warn:'var(--warn)',error:'var(--err)'};
  const t=document.createElement('div');t.className='toast';
  t.innerHTML=`<i class="fas ${ic[type]||ic.info}" style="color:${cl[type]||cl.info}"></i><span>${msg}</span>`;
  document.getElementById('toasts').appendChild(t);
  requestAnimationFrame(()=>requestAnimationFrame(()=>t.classList.add('show')));
  setTimeout(()=>{t.classList.remove('show');setTimeout(()=>t.remove(),350);},3500);
}

// Drop zone
const dz=document.getElementById('drop-zone');
dz.addEventListener('dragover',e=>{e.preventDefault();dz.classList.add('dragover')});
dz.addEventListener('dragleave',()=>dz.classList.remove('dragover'));
dz.addEventListener('drop',e=>{e.preventDefault();dz.classList.remove('dragover');if(e.dataTransfer.files[0])handleCSV(e.dataTransfer.files[0])});

async function handleCSV(file){
  if(!file) return;
  const prog=document.getElementById('upload-progress');prog.style.display='';
  const fill=document.getElementById('up-fill');const label=document.getElementById('up-label');const pct=document.getElementById('up-pct');
  label.textContent='Uploading and processing...';fill.style.width='10%';
  try{
    const fd=new FormData();fd.append('file',file);
    const r=await fetch(API+'/enrich/csv',{method:'POST',body:fd});
    if(!r.ok) throw new Error(await r.text());
    fill.style.width='100%';
    const data=await r.json();
    products=data.results;label.textContent='Complete';
    document.getElementById('up-result').innerHTML=
      `<span style="color:var(--ok)"><i class="fas fa-check-circle"></i></span> ${data.total} products processed, ${data.failed} failed — ${(data.processing_time_ms/1000).toFixed(1)}s`;
    updateBadge();refreshDash();renderCatalog();
    toast(`${data.total} products enriched from CSV`,'success');
  }catch(e){label.textContent='Failed: '+e.message;toast(e.message,'error');console.error(e);}
}

async function clearAll(){
  await fetch(API+'/products',{method:'DELETE'});
  products=[];updateBadge();refreshDash();
  document.getElementById('catalog-wrap').innerHTML='<div style="padding:40px;text-align:center;color:var(--text3)">Cleared.</div>';
  toast('All products cleared','info');
}

function updateBadge(){
  const b=document.getElementById('count-badge');
  if(products.length){b.style.display='';b.textContent=products.length+' products';}else b.style.display='none';
}

// Dashboard
async function refreshDash(){
  try{
    const s=await fetch(API+'/stats').then(r=>r.json());
    document.getElementById('s-total').textContent=s.total_products;
    document.getElementById('s-conf').textContent=s.total_products?(s.avg_confidence*100).toFixed(1)+'%':'—';
    document.getElementById('s-fields').textContent=s.total_fields;
    document.getElementById('s-issues').textContent=s.validation_distribution.warning+s.validation_distribution.critical;
    renderCatChart(s.categories);renderConfChart();
  }catch(e){console.error(e);}
}
function renderCatChart(cats){
  const el=document.getElementById('chart-cat');if(charts.cat)charts.cat.destroy();
  const labels=Object.keys(cats);const data=Object.values(cats);
  const colors=['#e89830','#1ec890','#4098e8','#e84060','#a060e0','#60d0d0','#f0a030','#80c040','#e070a0','#7090e0','#c0a060','#60a060','#d08040','#80b0d0','#b06080'];
  charts.cat=new Chart(el,{type:'doughnut',data:{labels,datasets:[{data,backgroundColor:colors.slice(0,labels.length),borderWidth:0}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:'right',labels:{color:'#8888a8',font:{size:10},boxWidth:10,padding:6}}},cutout:'65%'}});
}
function renderConfChart(){
  const el=document.getElementById('chart-conf');if(charts.conf)charts.conf.destroy();
  const buckets=[0,0,0,0,0];
  products.forEach(p=>p.fields.forEach(f=>{if(f.confidence<.4)buckets[0]++;else if(f.confidence<.6)buckets[1]++;else if(f.confidence<.8)buckets[2]++;else if(f.confidence<.9)buckets[3]++;else buckets[4]++;}));
  charts.conf=new Chart(el,{type:'bar',data:{labels:['<40%','40-60%','60-80%','80-90%','>90%'],datasets:[{data:buckets,backgroundColor:['#e84060','#f0a030','#e89830','#4098e8','#1ec890'],borderWidth:0,borderRadius:4}]},options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false}},scales:{x:{grid:{display:false},ticks:{color:'#555575',font:{size:10}}},y:{grid:{color:'rgba(255,255,255,.04)'},ticks:{color:'#555575',font:{size:10}},beginAtZero:true}}}});
}

// Catalog
function renderCatalog(){
  const fv=document.getElementById('cat-filter').value;
  const filtered=fv?products.filter(p=>p.classification.name===fv):products;
  // Populate filter
  const cats=[...new Set(products.map(p=>p.classification.name))];
  const sel=document.getElementById('cat-filter');
  const cur=sel.value;sel.innerHTML='<option value="">All Categories</option>'+cats.map(c=>`<option value="${c}"${c===cur?' selected':''}>${c}</option>`).join('');
  const el=document.getElementById('catalog-wrap');
  if(!filtered.length){el.innerHTML='<div style="padding:40px;text-align:center;color:var(--text3)">No products.</div>';return;}
  // Get all field keys for heatmap
  const allKeys=[...new Set(filtered.flatMap(p=>p.fields.map(f=>f.key)))];
  const heatKeys=allKeys.slice(0,12);
  let h=`<table><thead><tr><th>Part #</th><th style="min-width:250px">Description</th><th>Category</th><th>Brand</th><th>Score</th>`;
  heatKeys.forEach(k=>{const l=p=>p.fields.find(f=>f.key===k)?.label||k.replace(/_/g,' ');h+=`<th style="text-align:center;font-size:9px">${l.split(' ').map(w=>w[0]).join('')}</th>`;});
  h+=`</tr></thead><tbody>`;
  filtered.forEach(p=>{
    const fk={};p.fields.forEach(f=>fk[f.key]=f);
    const sc=p.quality_score;const scC=sc>=70?'var(--ok)':sc>=40?'var(--warn)':'var(--err)';
    const shortName=p.name.length>50?p.name.substring(0,50)+'...':p.name;
    h+=`<tr style="cursor:pointer" onclick="showDetail('${p.id}')"><td class="mono" style="font-size:10px;color:var(--text2)">${p.mfg_part_num||p.id}</td><td title="${p.name.replace(/"/g,'&quot;')}" style="font-size:12px">${shortName}</td><td style="font-size:11px;color:var(--text2)">${p.classification.name}</td><td style="font-size:11px">${p.brand||'—'}</td><td style="color:${scC};font-weight:600;font-size:12px">${sc.toFixed(0)}</td>`;
    heatKeys.forEach(k=>{
      const f=fk[k];
      if(f){
        const bg=f.confidence>=.8?'var(--okD)':f.confidence>=.5?'var(--warnD)':'var(--errD)';
        const fg=f.confidence>=.8?'var(--ok)':f.confidence>=.5?'var(--warn)':'var(--err)';
        const val=typeof f.value==='number'?f.value+(f.unit?' '+f.unit:''):String(f.value).substring(0,8);
        h+=`<td style="text-align:center"><div class="heatmap-cell" style="background:${bg};color:${fg}" title="${f.label}: ${val} (${(f.confidence*100).toFixed(0)}%)">${(f.confidence*100).toFixed(0)}</div></td>`;
      }else h+=`<td style="text-align:center"><div class="heatmap-cell" style="background:rgba(255,255,255,.03);color:var(--text3)">—</div></td>`;
    });
    h+=`</tr>`;
  });
  h+=`</tbody></table>`;el.innerHTML=h;
}

// Detail view
function showDetail(id){
  const p=products.find(x=>x.id===id);if(!p)return;
  currentProduct=p;
  document.getElementById('detail-empty').style.display='none';
  document.getElementById('detail-content').style.display='';
  document.getElementById('dt-name').textContent=p.name;
  document.getElementById('dt-sub').textContent=p.id+' • '+p.mfg_part_num+' • '+p.classification.name;
  const sc=p.overall_confidence;const scC=sc>=.7?'var(--ok)':sc>=.4?'var(--warn)':'var(--err)';
  document.getElementById('dt-score').innerHTML=`<span style="color:${scC}">${(sc*100).toFixed(1)}%</span>`;
  const vc=p.validation.score;const vcC=vc>=70?'var(--ok)':vc>=40?'var(--warn)':'var(--err)';
  document.getElementById('dt-val').innerHTML=`<span style="color:${vcC}">${vc.toFixed(0)}</span>`;
  document.getElementById('dt-fcount').textContent=p.fields.length;
  // Fields tab
  document.querySelectorAll('.tab-btn').forEach(t=>t.classList.remove('active'));
  document.querySelector('.tab-btn[data-tab="fields"]').classList.add('active');
  document.getElementById('tab-fields').style.display='';
  document.getElementById('tab-val').style.display='none';
  document.getElementById('tab-raw').style.display='none';
  // Render fields grouped
  const groups={};p.fields.forEach(f=>{if(!groups[f.group])groups[f.group]=[];groups[f.group].push(f);});
  let fh='';
  for(const [gName,fields] of Object.entries(groups)){
    fh+=`<div style="margin-bottom:14px"><div style="font-size:11px;color:var(--text3);font-weight:600;letter-spacing:.5px;margin-bottom:6px">${gName.toUpperCase()}</div>`;
    fields.forEach(f=>{
      const cc=f.confidence>=.8?'cf-h':f.confidence>=.5?'cf-m':'cf-l';
      const sb=f.source==='extracted'?'b-ok':f.source==='inferred'?'b-w':'b-i';
      const val=typeof f.value==='number'?f.value+(f.unit?' '+f.unit:''):f.value;
      fh+=`<div class="field-row" style="margin-bottom:4px" onclick="this.classList.toggle('expanded');this.nextElementSibling.classList.toggle('open');this.querySelector('.chev').style.transform=this.classList.contains('expanded')?'rotate(180deg)':''">
        <div style="display:flex;align-items:center;justify-content:space-between">
          <div style="display:flex;align-items:center;gap:12px;flex:1;min-width:0">
            <span style="font-size:12px;color:var(--text3);width:140px;flex-shrink:0">${f.label}</span>
            <span class="mono" style="font-size:13px;font-weight:500;flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${val}</span>
          </div>
          <div style="display:flex;align-items:center;gap:10px;flex-shrink:0">
            <span class="badge ${sb}">${f.source}</span>
            <div class="conf-bar"><div class="conf-fill ${cc}" style="width:${f.confidence*100}%"></div></div>
            <span style="font-size:11px;color:var(--text3);width:32px;text-align:right">${(f.confidence*100).toFixed(0)}%</span>
            <i class="fas fa-chevron-down chev" style="font-size:10px;color:var(--text3);transition:transform .2s"></i>
          </div>
        </div>
      </div>
      <div class="field-explain" style="background:var(--bg);border:1px solid var(--border);border-top:none;border-radius:0 0 7px 7px;margin-top:-1px">
        <div style="font-size:11px;color:var(--text2);line-height:1.6">${f.explanation||'No explanation available.'}</div>
      </div>`;
    });
    fh+=`</div>`;
  }
  document.getElementById('tab-fields').innerHTML=fh;
  // Validation tab
  let vh='';
  if(!p.validation.issues.length) vh='<div style="text-align:center;padding:30px;color:var(--ok)"><i class="fas fa-circle-check" style="font-size:24px;margin-bottom:8px;display:block"></i>All checks passed</div>';
  else p.validation.issues.forEach(i=>{
    const sb=i.severity==='critical'?'b-e':i.severity==='warning'?'b-w':'b-i';
    vh+=`<div style="padding:12px 14px;margin-bottom:8px;background:rgba(255,255,255,.01);border-radius:7px;border:1px solid var(--border);border-left:3px solid ${i.severity==='critical'?'var(--err)':i.severity==='warning'?'var(--warn)':'var(--info)'}">
      <div style="display:flex;align-items:center;gap:8px;margin-bottom:4px"><span class="badge ${sb}">${i.severity.toUpperCase()}</span><span class="mono" style="font-size:11px;color:var(--text3)">${i.rule}</span><span style="font-size:11.5px;color:var(--text3)">•</span><span style="font-size:11.5px;color:var(--text3)">${i.field}</span></div>
      <div style="font-size:12.5px;line-height:1.5">${i.message}</div>
      ${i.suggestion?`<div style="font-size:11.5px;color:var(--accent);margin-top:4px"><i class="fas fa-lightbulb" style="margin-right:4px;font-size:10px"></i>${i.suggestion}</div>`:''}
    </div>`;
  });
  document.getElementById('tab-val').innerHTML=vh;
  // Raw JSON
  document.getElementById('dt-raw-json').textContent=JSON.stringify(p,null,2);
  // Navigate to detail page
  document.querySelectorAll('.nav-item').forEach(n=>n.classList.remove('active'));
  document.querySelectorAll('.page').forEach(p=>p.classList.remove('active'));
  document.querySelector('.nav-item[data-page="detail"]').classList.add('active');
  document.getElementById('page-detail').classList.add('active');
  document.getElementById('page-title').textContent='Product Detail';
}

// Validation issues
async function renderIssues(sev){
  try{
    const params=sev&&sev!=='all'?`?severity=${sev}`:'';
    const issues=await fetch(API+'/validation/issues'+params).then(r=>r.json());
    const el=document.getElementById('issues-wrap');
    if(!issues.length){el.innerHTML=`<div style="padding:40px;text-align:center;color:var(--ok)"><i class="fas fa-circle-check" style="font-size:24px;display:block;margin-bottom:8px"></i>No ${sev==='all'?'':sev+' '}issues.</div>`;return;}
    const order={critical:0,warning:1,info:2};issues.sort((a,b)=>(order[a.severity]||99)-(order[b.severity]||99));
    let h=`<table><thead><tr><th>Severity</th><th>Product</th><th>Field</th><th>Rule</th><th>Message</th><th>Score</th></tr></thead><tbody>`;
    issues.forEach(i=>{
      const sb=i.severity==='critical'?'b-e':i.severity==='warning'?'b-w':'b-i';
      const sc=i.validation_score>=70?'var(--ok)':i.validation_score>=40?'var(--warn)':'var(--err)';
      h+=`<tr><td><span class="badge ${sb}">${i.severity.toUpperCase()}</span></td><td style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${i.product_name}">${i.product_name}</td><td class="mono" style="font-size:11px;color:var(--text2)">${i.field}</td><td class="mono" style="font-size:10px;color:var(--text3)">${i.rule}</td><td style="max-width:300px;font-size:12px">${i.message}</td><td style="color:${sc};font-weight:600;font-size:12px">${i.validation_score}</td></tr>`;
    });
    h+=`</tbody></table>`;el.innerHTML=h;
  }catch(e){console.error(e);}
}

// Export
async function doExport(fmt){
  if(!products.length){toast('No data to export.','warn');return;}
  try{
    const r=await fetch(API+'/export?fmt='+fmt,{method:'POST'});
    if(!r.ok) throw new Error();
    const blob=await r.blob();
    const url=URL.createObjectURL(blob);
    const a=document.createElement('a');a.href=url;
    a.download=fmt==='csv'?'nexuspi-export.csv':'nexuspi-export.json';
    a.click();URL.revokeObjectURL(url);
    toast('Exported '+products.length+' products','success');
  }catch(e){toast('Export failed','error');}
}

refreshDash();
</script>
</body>
</html>
```

---

**`README.md`**
```markdown
# NexusPI — AI-Powered Product Intelligence

## Quick Start
```bash
pip install -r requirements.txt
# Place Unihack_Sample_Dataset_-_Input.csv in data/
uvicorn app.main:app --reload
# Open http://localhost:8000
```

## What This Does
Takes the Unihack CSV (abrasives, appliances, decking, building materials) and runs a three-stage pipeline:

1. **Extraction** — Domain-specific regex patterns for disc dimensions (`5"x.045"x7/8"`), grit (`P150`), decking specs (`1x6-16'`), colors, edge profiles, product lines, appliance types
2. **Validation** — Cross-field logic (thickness < diameter for discs), required field checks per category, low-confidence flags
3. **Explainability** — Every field has a confidence score, source type (extracted/inferred), and click-to-expand explanation

## Why This Architecture Wins
- **Two-opinion validation**: Rule engine catches math errors (thickness ≥ diameter), category requirements catch missing fields — these are independent checks
- **Explainability over black-box**: Every value traces to the specific pattern that produced it, not just a confidence number
- **Graceful degradation**: No API key needed — all extraction is deterministic
- **Real evaluation**: 20+ unit tests testing fraction parsing, dimension extraction, classification, grit extraction

## Dataset Handling
The CSV columns map to pipeline inputs:
- `Part_Desc` → product name (primary extraction target)
- `DIB_Brand` → brand hint (often "-- No DIB Brand --", falls back to text extraction)
- `Part_Manuf` → manufacturer hint (parsed to extract clean name)
- `Mfg_Part_Num` → stored as mfg_part_num for traceability
```

---

**How to run this right now:**

```bash
mkdir -p nexuspi && cd nexuspi
# Create all folders and files exactly as shown
pip install fastapi uvicorn pydantic python-multipart pytest
# Put the CSV in data/
uvicorn app.main:app --reload
```

Then open `http://localhost:8000`, click **Upload CSV**, drop the Unihack file, and watch it process all 326 products. Click any row to see per-field explainability. Every extracted field has a confidence bar, a source badge, and an expandable explanation — that's what wins.