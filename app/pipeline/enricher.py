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