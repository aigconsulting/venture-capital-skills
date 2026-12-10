import copy
import json
import pathlib
import unittest

from scripts.validate_scouting import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "vc-investor-scout" / "references" / "example-scouting.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def inv(doc, iid):
    return next(i for i in doc["investors"] if i["id"] == iid)


class ValidateScouting(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_investor_needs_a_source(self):
        a = sample(); inv(a, "INV-01")["sources"] = []
        self.bad(a, "nessun investitore senza fonte")

    def test_mandate_needs_examined_dated_source(self):
        a = sample(); inv(a, "INV-01")["sources"][0]["examined"] = False
        self.bad(a, "mandato solo da fonte esaminata")
        a = sample(); inv(a, "INV-01")["sources"][0]["date"] = None
        self.bad(a, "mandato solo da fonte esaminata")

    def test_declaration_is_not_a_mandate_source(self):
        a = sample(); i = inv(a, "INV-02")
        i["mandate"] = {"sectors": ["agrifood tech"], "geographies": None, "stages": None, "ticket_min": None, "ticket_max": None, "currency": None}
        i["sources"][0]["examined"] = True
        self.bad(a, "mandato solo da fonte esaminata")

    def test_fit_si_needs_known_mandate(self):
        a = sample(); inv(a, "INV-01")["mandate"]["stages"] = None
        self.bad(a, "'si' ma mandato corrispondente non noto")

    def test_overall_derives_from_criteria(self):
        a = sample(); inv(a, "INV-01")["fit"]["stage"] = "non_noto"
        self.bad(a, "deve discendere dai criteri")
        i = inv(a, "INV-01"); i["fit_overall"] = "non_noto"; i["status"] = "DA_CONFERMARE"; i["gaps"] = ["verificare lo stadio"]
        self.assertEqual(validate(a), [])

    def test_ticket_over_requested_capital_is_not_compatible(self):
        a = sample(); i = inv(a, "INV-01")
        i["mandate"]["ticket_min"] = 3000000; i["mandate"]["ticket_max"] = 5000000
        i["fit"]["ticket"] = "no"; i["fit_overall"] = "non_compatibile"
        self.assertEqual(validate(a), [])

    def test_ticket_range_and_currency(self):
        a = sample(); inv(a, "INV-01")["mandate"]["ticket_min"] = 9000000
        self.bad(a, "ticket_min maggiore")
        a = sample(); inv(a, "INV-01")["mandate"]["currency"] = None
        self.bad(a, "currency")

    def test_forbidden_scores_and_contacts(self):
        for k in ("score", "ranking", "probabilita", "disponibilita_capitale", "email", "telefono", "outreach"):
            a = sample(); inv(a, "INV-01")[k] = 1
            self.bad(a, "campo non ammesso")

    def test_application_channel_is_public_url_only(self):
        a = sample(); inv(a, "INV-01")["application_channel"] = {"url": "mailto:persona@fondo.example"}
        self.bad(a, "url pubblico")
        a = sample(); inv(a, "INV-01")["application_channel"] = {"url": "https://x.example/?to=a@b.c"}
        self.bad(a, "email non ammessi")

    def test_type_distinguished(self):
        a = sample(); inv(a, "INV-02")["type"] = "fondo"
        self.bad(a, "type")

    def test_verified_needs_examined_source(self):
        a = sample(); inv(a, "INV-01")["sources"][0]["examined"] = False
        self.bad(a, "VERIFICATO richiede")

    def test_verified_needs_known_mandate(self):
        a = sample(); i = inv(a, "INV-02"); i["status"] = "VERIFICATO"; i["gaps"] = []
        i["sources"][0].update({"kind": "sito", "date": "2026-02-01", "examined": True})
        self.bad(a, "VERIFICATO richiede il mandato noto")

    def test_outcome_word_is_not_a_status(self):
        a = sample(); inv(a, "INV-02")["status"] = "PARZIALE"
        errs = validate(a)
        self.assertTrue(any("sono esiti della scheda" in e and "CONFLITTO_FONTI" in e for e in errs), errs)

    def test_unverified_needs_gaps(self):
        a = sample(); inv(a, "INV-02")["gaps"] = []
        self.bad(a, "lacune")

    def test_no_investors_only_when_blocked(self):
        a = sample(); a["investors"] = []; a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "investors")

    def test_profile_nulls_allowed_but_not_for_complete(self):
        a = sample(); a["context"]["stage"] = None; a["context"]["capital_sought"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "profilo incompleto")

    def test_conflict_status_and_vocabulary(self):
        a = sample(); i = inv(a, "INV-02"); i["status"] = "CONFLITTO_FONTI"; i["gaps"] = ["risolvere"]
        self.assertEqual(validate(a), [])
        i["status"] = "STATO_INESISTENTE"
        self.bad(a, "vocabolario")


if __name__ == "__main__":
    unittest.main()
