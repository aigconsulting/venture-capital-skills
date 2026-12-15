"""Tema 8: nessun dato dedotto (settore, tipo di investitore, giurisdizione, forma societaria, stadio e obiettivo)."""
import copy
import json
import pathlib
import unittest

from scripts import validate_cap_table as cap
from scripts import validate_due_diligence as dd
from scripts import validate_readiness as rd
from scripts import validate_scouting as scout

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(skill, name):
    return copy.deepcopy(json.loads((ROOT / skill / "references" / name).read_text(encoding="utf-8")))


class Base(unittest.TestCase):
    def bad(self, validate, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")


class NoDeduction(Base):
    def test_jurisdiction_not_from_city(self):
        a = load("vc-due-diligence-planner", "example-due-diligence.json")
        a["context"]["refs"]["jurisdiction"] = "«siamo una startup di Roma»"
        self.bad(dd.validate, a, "non compare nella citazione")
        a["context"]["refs"] = {}
        self.bad(dd.validate, a, "senza riferimento")
        a["context"]["jurisdiction"] = None
        self.assertFalse(any("jurisdiction" in e for e in dd.validate(a)))

    def test_jurisdiction_from_examined_document(self):
        a = load("vc-due-diligence-planner", "example-due-diligence.json")
        ex = [d["id"] for d in a["documents"] if d.get("state") == "esaminato"]
        self.assertTrue(ex)
        a["context"]["refs"]["jurisdiction"] = ex[0]
        self.assertEqual(dd.validate(a), [])

    def test_readiness_round_seed_split(self):
        a = load("vc-investment-readiness", "example-readiness.json")
        self.assertEqual((a["context"]["stage"], a["context"]["objective"]), ("seed", "round seed"))
        self.assertEqual(rd.validate(a), [])
        a["context"]["refs"]["stage"] = "«vogliamo raccogliere capitale»"
        self.bad(rd.validate, a, "context.stage")

    def test_sector_not_from_company_name(self):
        a = load("vc-investor-scout", "example-scouting.json")
        a["context"]["refs"] = {"sector": "«Startup Demo S.r.l.»"}
        self.bad(scout.validate, a, "non compare nella citazione")
        a["context"]["refs"] = {"settore": "«agrifood tech»"}
        self.bad(scout.validate, a, "campo non previsto")

    def test_investor_type_needs_quote(self):
        a = load("vc-investor-scout", "example-scouting.json")
        a["investors"][0]["type_ref"] = None
        self.bad(scout.validate, a, "type_ref")
        a["investors"][0]["type"] = "non_noto"
        self.assertFalse(any("type_ref" in e for e in scout.validate(a)))

    def test_unknown_phrase_in_context(self):
        a = load("vc-investor-scout", "example-scouting.json")
        a["context"]["stage"] = "seed (data non indicata)"
        self.bad(scout.validate, a, "descrive un dato ignoto")

    def test_legal_form_and_capital_unit(self):
        a = load("vc-cap-table-simulator", "example-cap-table.json")
        a["context"]["capital_unit"] = "azioni"
        self.bad(cap.validate, a, "una S.r.l. ha quote")
        a["context"]["capital_unit"] = "titoli"
        self.bad(cap.validate, a, "context.capital_unit")
        a = load("vc-cap-table-simulator", "example-cap-table.json")
        a["context"]["refs"] = {}
        self.bad(cap.validate, a, "context.legal_form")


if __name__ == "__main__":
    unittest.main()


class MinimumDocuments(Base):
    """Tema 9: perimetro documentale minimo prima di COMPLETO."""

    def test_dd_minimum_listed(self):
        a = load("vc-due-diligence-planner", "example-due-diligence.json")
        a["documents"] = [x for x in a["documents"] if x["id"] != "DOC-10"]
        self.bad(dd.validate, a, "manca libro soci")
        a = load("vc-due-diligence-planner", "example-due-diligence.json")
        a["documents"] = [x for x in a["documents"] if "Bilancio" not in x["title"]]
        self.bad(dd.validate, a, "manca bilancio")

    def test_dd_minimum_not_examined_blocks_complete(self):
        from tests.test_validate_due_diligence import complete
        a = complete()
        self.assertEqual(dd.validate(a), [])
        libro = next(x for x in a["documents"] if x["title"] == "Libro soci")
        libro.update(state="mancante", ref=None, date=None, date_precision=None, examined=False, status="MANCANTE",
                     origin="proposto_dalla_skill")
        self.bad(dd.validate, a, "COMPLETO incompatibile")

    def test_readiness_governance_needs_libro_soci(self):
        a = load("vc-investment-readiness", "example-readiness.json")
        for e in a["evidence"]:
            if e["area"] == "governance":
                e["title"] = "Patti parasociali"
        self.bad(rd.validate, a, "manca libro soci")
