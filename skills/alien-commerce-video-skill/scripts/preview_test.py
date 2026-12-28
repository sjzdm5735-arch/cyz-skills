"""Offline test for draft-only contract, using synthetic assets."""
import copy,json
from pathlib import Path
from preview_check import check
p=Path(__file__).resolve().parents[1]/"examples"/"quick-preview.json"
good=json.loads(p.read_text(encoding="utf-8"))
assert check(good)=={"status":"draft_structure_valid","shots":3,"duration":30,"production_authorized":False}
tests=[
("gap",lambda d:d["shots"][1].update(start=11)),
("overlap",lambda d:d["shots"][1].update(start=9)),
("wrong duration",lambda d:d.update(duration=31)),
("bad transition",lambda d:d["shots"][1].update({"in":"unrelated"})),
("unknown asset",lambda d:d["shots"][0]["refs"].append("missing")),
("unconfirmed approval",lambda d:d.update(status="approved")),
("provider field",lambda d:d.update(api_key="placeholder")),
("actual media",lambda d:d["assets"][0].update(status="confirmed")),
("dialogue beyond segment",lambda d:d["shots"][0]["dialogue"][0].update(to=11)),
("duplicate ID",lambda d:d["shots"][1].update(id="M01")),
("speaker not in shot",lambda d:d["shots"][0]["dialogue"][0].update(speaker="X")),
("empty prompt",lambda d:d["shots"][0].update(prompt="")),
("selected engine",lambda d:d.update(model="some-model")),
("nonfinite duration",lambda d:d.update(duration=float("inf"))),
]
for name,mutate in tests:
    d=copy.deepcopy(good);mutate(d)
    try:check(d)
    except ValueError:pass
    else:raise AssertionError(name)
print("PASS: 1 valid + 14 negative preview assertions; no generation")
