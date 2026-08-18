from __future__ import annotations
import re, logging
from typing import Optional
from app.models.schemas import ExtractedField, Classification, FieldSource

logger = logging.getLogger(__name__)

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
    (re.compile(r"(?:electric|gas)\s*(?:dryer|drying)|\bDR\d|\bDF\d|\bDV\d|\bDC\d|\bWKE\d", re.I), "Dryer", "Appliance > Dryer"),
    (re.compile(r"washer\b(?!.*dryer)|\bTV\d|\bTC\d|\bTR\d|\bFF\d|\bMVW\d|\bPTW\d", re.I), "Washer", "Appliance > Washer"),
    (re.compile(r"laundry\s*center", re.I), "Laundry Center", "Appliance > Laundry Center"),
    (re.compile(r"decking|deck\b", re.I), "Composite Decking", "Building Material > Decking"),
    (re.compile(r"fascia", re.I), "PVC Fascia", "Building Material > Fascia"),
    (re.compile(r"post\s*sleeve|post\s*trim|support\s*post|blank\s*post|\bpost\b.*railing", re.I), "Railing Post", "Building Material > Railing Post"),
    (re.compile(r"rail\s*kit|railing", re.I), "Railing System", "Building Material > Railing"),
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

DISC_DIM_RE = re.compile(r'(\d+(?:-\d+/\d+)?)\"x([\d.]+(?:/\d+)?)\"x([\d-]+(?:/\d+)?(?:-\d+)?)\"')
GRIT_RE = re.compile(r'\b(P\d{2,3}|(\d+)\s*grit)\b', re.I)
DECK_DIM_RE = re.compile(r'(\d+(?:/\d+)?(?:n)?x\d+(?:/\d+)?)-(\d+)')
DECK_DIM_SIMPLE_RE = re.compile(r'(\d+(?:/\d+)?x\d+(?:/\d+)?)-(\d+)')
DECK_FASCIA_RE = re.compile(r'(\d+x\d+)-(\d+\')')
QTY_RE = re.compile(r'(\d+)\s*(?:Disc|disc|pc|Pc|Box|box|sheet)/?(?:Box|box)?', re.I)
FUEL_RE = re.compile(r'\b(Elect|Gas)\b', re.I)
EDGE_PROFILE_RE = re.compile(r'(Sq\s*Edge|Grooved|Groov|Flat\s*Edge)', re.I)

DECK_COLORS = ["Coastline","Carmel","Jasper","Island Mist","Rainier","Hatteras","Salt Flat","Honey Grove","Tide Pool","Cinnamon Cove","Golden Hour","Pebble Beach","Malted Barley","Millstone","Whiskey Barrel","Brownstone","Slate Gray","English Walnut","Mahogany","Weathered Teak","American Walnut","Castle Gate","French White Oak","Biscayne","Cinnamon","Clay","Charcoal Black","Dark Chocolate","Light Buff","Light Chocolate"]
DECK_LINES = [(re.compile(r"vintage\s*azek",re.I),"Vintage Azek"),(re.compile(r"landmark\s*azek",re.I),"Landmark Azek"),(re.compile(r"harvest\s*azek",re.I),"Harvest Azek"),(re.compile(r"transcend\s*lineage",re.I),"Trex Transcend Lineage"),(re.compile(r"enhance\s*naturals",re.I),"Trex Enhance Naturals"),(re.compile(r"enhance\s*basics",re.I),"Trex Enhance Basics"),(re.compile(r"select\s*2\.0",re.I),"Trex Select 2.0"),(re.compile(r"select\s*(?!2)",re.I),"Trex Select")]
APPLIANCE_COLORS = {"SS":"Stainless Steel","BSS":"Black Stainless Steel","Bk":"Black","Wh":"White","DG":"Graphite","BN":"Black","WN":"White","BW":"Black/White","RZ":"White"}
MATERIAL_PATTERNS = [(re.compile(r"PVC",re.I),"PVC"),(re.compile(r"composite",re.I),"Composite"),(re.compile(r"aluminum|alum\b",re.I),"Aluminum"),(re.compile(r"carbon\s*steel|steel",re.I),"Steel"),(re.compile(r"ceramic",re.I),"Ceramic"),(re.compile(r"vinyl",re.I),"Vinyl"),(re.compile(r"doug\s*fir",re.I),"Douglas Fir"),(re.compile(r"OSB|oriented\s*strand",re.I),"OSB"),(re.compile(r"gypsum",re.I),"Gypsum"),(re.compile(r"cubitron",re.I),"Cubitron II"),(re.compile(r"aluminum\s*oxide|alumina",re.I),"Aluminum Oxide"),(re.compile(r"zirconia",re.I),"Zirconia Alumina"),(re.compile(r"silicon\s*carbide",re.I),"Silicon Carbide")]
BRANDS = sorted(["3M","Diablo","Milwaukee","Mirka","Freud","Trex","TimberTech","Azek","Speed Queen","Kitchen Aid","KitchenAid","GE","LG","United Window & Door","PROVIA","ProVia","Velux","HAGER","Certainteed","CertainTeed","Huber","Premier Metals","DSI Westbury","AJM","Commodity","Wera","Emseal","Rees Cast Stone","Boise Cascade","Parksite","Palmer Donavin","U S Lumber","Westwood Lumber","Appliance Dealers Cooperative"], key=len, reverse=True)
_BRAND_RE = re.compile(r"\b(" + "|".join(re.escape(b) for b in BRANDS) + r")\b", re.I)

def _parse_frac(value):
    if value is None:
        return 0.0
    text = str(value).strip()
    if not text:
        return 0.0

    if text.startswith("."):
        text = "0" + text

    whole_match = re.match(r"^(\d+)\s*-\s*(\d+)\/(\d+)$", text)
    if whole_match:
        whole = float(int(whole_match.group(1)))
        num = float(int(whole_match.group(2)))
        denom = float(int(whole_match.group(3)))
        return whole + (num / denom)

    fraction_match = re.match(r"^(\d+)\/(\d+)$", text)
    if fraction_match:
        return float(int(fraction_match.group(1))) / float(int(fraction_match.group(2)))

    try:
        return float(text)
    except ValueError:
        return 0.0


def _pf(s):
    return _parse_frac(s)

class Extractor:
    def classify(self, text, brand_hint=""):
        for pat, name, path in PRODUCT_TYPES:
            if pat.search(text):
                return Classification(name=name, path=path, confidence=0.91, source=FieldSource.EXTRACTED, explanation=f'Product type "{name}" identified via pattern.',group="")
        return Classification(name="Unclassified", path="Uncategorized", confidence=0.1, source=FieldSource.DEFAULT, explanation="No pattern matched.")

    def extract_brand(self, text, brand_hint=""):
        if brand_hint and brand_hint not in ("-- No DIB Brand --","-- Unbranded --","COMMODITY - UNBRANDED",""):
            return ExtractedField(key="brand",label="Brand",value=brand_hint.strip(),confidence=0.95,source=FieldSource.EXTRACTED,explanation=f'Brand from DIB_Brand column: "{brand_hint.strip()}".',group="Identity")
        m = _BRAND_RE.search(text)
        if m:
            return ExtractedField(key="brand",label="Brand",value=m.group(1),confidence=0.93,raw_match=m.group(0),source=FieldSource.EXTRACTED,explanation=f'Brand "{m.group(1)}" from text.',group="Identity")
        return None

    def extract_manufacturer(self, mfg_hint=""):
        if mfg_hint and mfg_hint not in ("-","","-- No DIB Brand --"):
            clean = re.sub(r"\s*\([^)]+\)\s*$","",mfg_hint).strip()
            if clean:
                return ExtractedField(key="manufacturer",label="Manufacturer",value=clean,confidence=0.96,source=FieldSource.EXTRACTED,explanation=f'Manufacturer from Part_Manuf: "{clean}".',group="Identity")
        return None

    def extract_disc_dimensions(self, text):
        results=[]; seen=set()
        for m in DISC_DIM_RE.finditer(text):
            dia=_pf(m.group(1)); thick=_pf(m.group(2)); arb=_pf(m.group(3))
            if "diameter" not in seen:
                seen.add("diameter"); results.append(ExtractedField(key="diameter",label="Diameter",value=dia,unit="in",raw_match=m.group(0),confidence=0.94,source=FieldSource.EXTRACTED,explanation=f'Diameter {dia}" from "{m.group(0)}".',group="Dimensions"))
            if "thickness" not in seen:
                seen.add("thickness"); results.append(ExtractedField(key="thickness",label="Thickness",value=thick,unit="in",confidence=0.94,source=FieldSource.EXTRACTED,explanation=f'Thickness {thick}" from "{m.group(0)}".',group="Dimensions"))
            if "arbor_size" not in seen:
                seen.add("arbor_size"); results.append(ExtractedField(key="arbor_size",label="Arbor Size",value=arb,unit="in",confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Arbor {arb}" from "{m.group(0)}".',group="Dimensions"))
            break
        return results

    def extract_grit(self, text):
        m = GRIT_RE.search(text)
        if m:
            val = m.group(1) if m.group(1) else "P"+m.group(2)
            return ExtractedField(key="grit",label="Grit Size",value=val,unit="",raw_match=m.group(0),confidence=0.95,source=FieldSource.EXTRACTED,explanation=f'Grit "{val}" extracted.',group="Abrasive Specs")
        return None

    def extract_quantity(self, text):
        m = QTY_RE.search(text)
        if m: return ExtractedField(key="quantity_per_unit",label="Quantity Per Unit",value=int(m.group(1)),unit="pcs",raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Quantity {m.group(1)} from "{m.group(0)}".',group="Packaging")
        return None

    def extract_abrasive_type(self, text):
        for pat, label in [(re.compile(r"ceramic\+",re.I),"Ceramic"),(re.compile(r"performance\+",re.I),"Performance+"),(re.compile(r"perform\+",re.I),"Perform+"),(re.compile(r"cubitron\s*II",re.I),"Cubitron II"),(re.compile(r"stikit",re.I),"Stikit"),(re.compile(r"hiolit",re.I),"HIOLIT"),(re.compile(r"abranet",re.I),"Abranet"),(re.compile(r"speed\s*demon",re.I),"Speed Demon"),(re.compile(r"steel\s*demon",re.I),"Steel Demon"),(re.compile(r"diablo",re.I),"Diablo")]:
            m = pat.search(text)
            if m: return ExtractedField(key="product_line",label="Product Line",value=m.group(0).strip(),raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Product line: "{m.group(0).strip()}".',group="Identity")
        return None

    def extract_application(self, text):
        for pat, val in [(re.compile(r"\bmetal\b(?!\s*mortar)",re.I),"Metal"),(re.compile(r"masonry",re.I),"Masonry"),(re.compile(r"wood|timber",re.I),"Wood"),(re.compile(r"concrete",re.I),"Concrete"),(re.compile(r"stainless|inox",re.I),"Stainless Steel")]:
            if pat.search(text): return ExtractedField(key="application",label="Application",value=val,confidence=0.88,source=FieldSource.INFERRED,explanation=f'Application "{val}" inferred.',group="Specifications")
        return None

    def extract_deck_dimensions(self, text):
        results=[]; seen=set()
        m = DECK_DIM_RE.search(text) or DECK_DIM_SIMPLE_RE.search(text)
        if m:
            size_str=m.group(1); length=int(m.group(2))
            parts=re.split(r"x|n",size_str)
            if len(parts)>=2:
                thick=_pf(parts[0]); width=_pf(parts[1])
                if "thickness" not in seen:
                    seen.add("thickness"); results.append(ExtractedField(key="thickness",label="Board Thickness",value=thick,unit="in",raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Thickness {thick}" from "{m.group(0)}".',group="Dimensions"))
                if "width" not in seen:
                    seen.add("width"); results.append(ExtractedField(key="width",label="Board Width",value=width,unit="in",confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Width {width}" from "{m.group(0)}".',group="Dimensions"))
            if "length" not in seen:
                seen.add("length"); results.append(ExtractedField(key="length",label="Board Length",value=length,unit="ft",confidence=0.95,source=FieldSource.EXTRACTED,explanation=f'Length {length}\'.',group="Dimensions"))
        fm = DECK_FASCIA_RE.search(text)
        if fm and "width" not in seen:
            parts=fm.group(1).split("x")
            if len(parts)==2:
                seen.add("width"); seen.add("length")
                results.append(ExtractedField(key="width",label="Board Width",value=_pf(parts[1]),unit="in",raw_match=fm.group(0),confidence=0.92,source=FieldSource.EXTRACTED,explanation=f'Fascia width from "{fm.group(0)}".',group="Dimensions"))
                results.append(ExtractedField(key="length",label="Board Length",value=int(fm.group(2)),unit="ft",confidence=0.95,source=FieldSource.EXTRACTED,explanation=f'Fascia length {fm.group(2)}\'.',group="Dimensions"))
        return results

    def extract_deck_color(self, text):
        for c in DECK_COLORS:
            if re.search(rf"\b{re.escape(c)}\b",text,re.I):
                return ExtractedField(key="color",label="Color",value=c,raw_match=c,confidence=0.95,source=FieldSource.EXTRACTED,explanation=f'Color "{c}" extracted.',group="Aesthetics")
        return None

    def extract_edge_profile(self, text):
        m = EDGE_PROFILE_RE.search(text)
        if m:
            val="Grooved" if "groov" in m.group(1).lower() else "Square Edge"
            return ExtractedField(key="edge_profile",label="Edge Profile",value=val,raw_match=m.group(0),confidence=0.94,source=FieldSource.EXTRACTED,explanation=f'Edge: "{val}" from "{m.group(0)}".',group="Specifications")
        return None

    def extract_deck_line(self, text):
        for pat, name in DECK_LINES:
            m=pat.search(text)
            if m: return ExtractedField(key="product_line",label="Product Line",value=name,raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Line: "{name}".',group="Identity")
        return None

    def extract_deck_material(self, text):
        for pat, val in [(re.compile(r"PVC\s*decking",re.I),"PVC"),(re.compile(r"composite\s*(?:decking|baluster)",re.I),"Composite"),(re.compile(r"alum\s*(?:railing|baluster|post)",re.I),"Aluminum")]:
            m=pat.search(text)
            if m: return ExtractedField(key="material",label="Material",value=val,raw_match=m.group(0),confidence=0.92,source=FieldSource.EXTRACTED,explanation=f'Material: "{val}".',group="Material")
        return None

    def extract_railing_type(self, text):
        for pat, val in [(re.compile(r"\bStair\b",re.I),"Stair"),(re.compile(r"\bHoriz\b",re.I),"Horizontal"),(re.compile(r"\bStr\b|\bStraight\b",re.I),"Straight"),(re.compile(r"\bClassic\b",re.I),"Classic")]:
            m=pat.search(text)
            if m: return ExtractedField(key="railing_type",label="Railing Type",value=val,raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Railing: "{val}".',group="Specifications")
        return None

    def extract_baluster_type(self, text):
        for pat, val in [(re.compile(r"Rnd\s*Black\s*Alum",re.I),"Round Black Aluminum"),(re.compile(r"Sq\s*(?:Black\s*)?Alum|Sq\s*Composite",re.I),"Square"),(re.compile(r"Black\s*Alum",re.I),"Black Aluminum"),(re.compile(r"Composite\s*Bal",re.I),"Composite")]:
            m=pat.search(text)
            if m: return ExtractedField(key="baluster_type",label="Baluster Type",value=val,raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,explanation=f'Baluster: "{val}".',group="Specifications")
        return None

    def extract_appliance_type_detail(self, text, cat):
        if "Dryer" in cat:
            m=FUEL_RE.search(text)
            if m: return ExtractedField(key="fuel_type",label="Fuel Type",value=m.group(1),raw_match=m.group(0),confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Fuel: "{m.group(1)}".',group="Specifications")
        if "Dishwasher" in cat or "Washer" in cat:
            for abbr, full in APPLIANCE_COLORS.items():
                if re.search(rf"\b{re.escape(abbr)}\b",text):
                    return ExtractedField(key="color",label="Color",value=full,raw_match=abbr,confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Color "{full}" from "{abbr}".',group="Aesthetics")
        return None

    def extract_appliance_brand(self, text):
        for pat, val in [(re.compile(r"\bGE\b(?!\s*[A-Z])",re.I),"GE"),(re.compile(r"\bLG\b",re.I),"LG"),(re.compile(r"\bKitchen\s*Aid\b",re.I),"KitchenAid"),(re.compile(r"\bSpeed\s*Queen\b",re.I),"Speed Queen")]:
            m=pat.search(text)
            if m: return ExtractedField(key="appliance_brand",label="Appliance Brand",value=val,raw_match=m.group(0),confidence=0.92,source=FieldSource.EXTRACTED,explanation=f'Brand: "{val}".',group="Identity")
        return None

    def extract_display_only(self, text):
        if re.search(r"display\s*only",text,re.I):
            return ExtractedField(key="display_only",label="Display Only",value=True,confidence=0.95,source=FieldSource.EXTRACTED,explanation="Display Only flag detected.",group="Status")
        return None

    def extract_material_general(self, text):
        for pat, val in MATERIAL_PATTERNS:
            m=pat.search(text)
            if m: return ExtractedField(key="material",label="Material",value=val,raw_match=m.group(0),confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Material: "{val}" from "{m.group(0)}".',group="Material")
        return None

    def extract_general_dimensions(self, text):
        results=[]; seen=set()
        m=re.search(r"(\d+)x(\d+)",text)
        if m and "dim1" not in seen:
            seen.add("dim1"); results.append(ExtractedField(key="dimension_1",label="Dimension 1",value=int(m.group(1)),unit="in",raw_match=m.group(0),confidence=0.75,source=FieldSource.EXTRACTED,explanation=f'Dim: "{m.group(0)}".',group="Dimensions"))
        m=re.search(r"([\d.]+)x([\d.]+)",text)
        if m and "dim1" not in seen:
            seen.add("dim1"); results.append(ExtractedField(key="dimension_1",label="Dimension 1",value=float(m.group(1)),unit="in",raw_match=m.group(0),confidence=0.72,source=FieldSource.EXTRACTED,explanation=f'Dim: "{m.group(0)}".',group="Dimensions"))
        m=re.search(r"(\d+)\"x([\d-]+/\d+)\"",text)
        if m and "width" not in seen:
            seen.add("width"); seen.add("height")
            results.append(ExtractedField(key="width",label="Width",value=int(m.group(1)),unit="in",raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,explanation=f'Width {m.group(1)}".',group="Dimensions"))
            results.append(ExtractedField(key="height",label="Height",value=m.group(2),unit="in",confidence=0.88,source=FieldSource.EXTRACTED,explanation=f'Height {m.group(2)}".',group="Dimensions"))
        m=re.search(r"([\d/]+)x(\d+)'",text)
        if m and "width" not in seen:
            seen.add("width"); seen.add("length")
            results.append(ExtractedField(key="width",label="Width",value=_pf(m.group(1)),unit="in",raw_match=m.group(0),confidence=0.87,source=FieldSource.EXTRACTED,explanation=f'Width from "{m.group(0)}".',group="Dimensions"))
            results.append(ExtractedField(key="length",label="Length",value=int(m.group(2)),unit="ft",confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Length {m.group(2)}\'.',group="Dimensions"))
        m=re.search(r"(\d+)x(\d+)(?!')",text)
        if m and "width" not in seen:
            seen.add("width"); results.append(ExtractedField(key="width",label="Width",value=int(m.group(1)),unit="ft",raw_match=m.group(0),confidence=0.78,source=FieldSource.INFERRED,explanation=f'Assumed ft from "{m.group(0)}".',group="Dimensions"))
        return results

    def extract_mortar_specs(self, text):
        results=[]
        m=re.search(r"^([\w\s]+?)\s+(\d+-[A-Z])",text.strip())
        if m: results.append(ExtractedField(key="color",label="Color",value=m.group(1).strip(),confidence=0.90,source=FieldSource.EXTRACTED,explanation=f'Mortar color: "{m.group(1).strip()}".',group="Aesthetics"))
        m2=re.search(r"Type\s*(\w+)",text,re.I)
        if m2: results.append(ExtractedField(key="mortar_type",label="Mortar Type",value="Type "+m2.group(1),raw_match=m2.group(0),confidence=0.93,source=FieldSource.EXTRACTED,explanation=f'Type: "{m2.group(0)}".',group="Specifications"))
        return results

    def extract_door_dimensions(self, text):
        results=[]; seen=set()
        m=re.search(r"(\d+(?:\.\d+)?)x(\d+(?:\.\d+)?)\s*(?:Bsmt|basement|Slider|slider)?",text)
        if m and "width" not in seen:
            seen.add("width"); seen.add("height")
            results.append(ExtractedField(key="width",label="Width",value=float(m.group(1)),unit="in",raw_match=m.group(0),confidence=0.88,source=FieldSource.EXTRACTED,explanation=f'Width from "{m.group(0)}".',group="Dimensions"))
            results.append(ExtractedField(key="height",label="Height",value=float(m.group(2)),unit="in",confidence=0.88,source=FieldSource.EXTRACTED,explanation=f'Height from "{m.group(0)}".',group="Dimensions"))
        return results