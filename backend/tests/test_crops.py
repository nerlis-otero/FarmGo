import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "app"))

from contracts import IdCultivo  # noqa: E402


def read(name):
    with open(ROOT / "data" / name, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_cultivos_match_contract():
    ids = {r["id_cultivo"] for r in read("crops.csv")}
    assert ids == {c.value for c in IdCultivo}


def test_rotaciones_use_valid_cultivos():
    ids = {c.value for c in IdCultivo}
    for r in read("rotations.csv"):
        for k in ("temporada_1", "temporada_2", "temporada_3"):
            assert r[k] in ids, r["template_id"]