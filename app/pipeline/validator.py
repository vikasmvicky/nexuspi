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