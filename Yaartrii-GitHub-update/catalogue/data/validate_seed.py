import json
from pathlib import Path
p=Path(__file__).parent
def load(n): return json.loads((p/(n+".json")).read_text())
for n in ["destinations","stays","local_food","restaurants"]:
 a=load(n); assert len({x["id"] for x in a})==len(a); print(n,len(a))
for a in load("stays"): assert not a["bookable"] and a["nightly_rate_inr"] is None
for a in load("restaurants"): assert not a["orderable"]
print("Seed integrity checks passed")
