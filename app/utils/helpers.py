import itertools
_id = itertools.count(1)
def generate_id(): return f"PI-{next(_id):04d}"