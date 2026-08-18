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