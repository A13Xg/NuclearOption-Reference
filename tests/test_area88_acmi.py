"""analysis/area88/scripts/acmi.py keeps an object's type when the recorder later logs it hidden with an empty Type."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "analysis", "area88", "scripts"))
import acmi  # noqa: E402

ACMI = """FileType=text/acmi/tacview
0,ReferenceTime=2026-10-22T08:01:42Z,Title=Area 88
#1.0
E0,Name=SAH-46 Chicane,Coalition=Boscali,Type=Air+Rotorcraft,CallSign=SAH-46 E0
E0,T=0.1|-0.1|137.6|0|0|68.9|27679.9|-19393.6|68.9
#9.0
E0,Visible=0.0,Type=
-E0
"""


def test_empty_type_does_not_blank_the_real_type(tmp_path):
    p = tmp_path / "a.acmi"
    p.write_text(ACMI, encoding="utf-8")
    _, objs, _ = acmi.parse(str(p))
    o = objs["E0"]
    assert o.type == "Air+Rotorcraft" and o.kind() == "aircraft" and o.died == 9.0
