from app.models.schemas import *

class Scorer:
    def score(self, fields, classification, validation):
        if not fields: return 0.0, 0.0
        mc = sum(f.confidence for f in fields)/len(fields)
        vs = validation.score/100
        oc = mc*0.6 + vs*0.3 + classification.confidence*0.1
        qs = mc*100*0.4 + validation.score*0.5 + classification.confidence*100*0.1
        return round(max(0,min(1,oc)),4), round(max(0,min(100,qs)),2)