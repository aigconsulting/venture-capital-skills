import copy
import unittest
from datetime import date

from scripts import vc_common as C

AS_OF = date(2026, 12, 15)
BASE = {"source": "documento", "origin": "citato_dall_utente", "state": "esaminato", "ref": "statuto incollato",
        "date": "2026-02-10", "date_precision": "giorno", "date_kind": "versione", "date_note": None,
        "examined": True, "status": "VERIFICATO", "reference": None, "reason": None}


def run(**kw):
    d = copy.deepcopy(BASE)
    d.update(kw)
    errors = []
    C.check_document(d, "DOC-01", errors, AS_OF)
    return errors


class DocumentDates(unittest.TestCase):
    """Tema 2: un documento incollato ed esaminato è VERIFICATO solo con una data leggibile, anche parziale."""

    def test_examined_with_full_or_partial_date_is_verified(self):
        self.assertEqual(run(), [])
        self.assertEqual(run(date="2025", date_precision="anno", date_kind="chiusura_esercizio"), [])
        self.assertEqual(run(date="2026-10", date_precision="mese"), [])

    def test_precision_must_match_the_written_date(self):
        self.assertTrue(any("date_precision" in e for e in run(date="2025", date_precision="giorno")))
        self.assertTrue(any("date_precision" in e for e in run(date="2025-10-01", date_precision=None)))
        self.assertTrue(any("date_kind" in e for e in run(date_kind="boh")))
        self.assertTrue(any("mai testo libero" in e for e in run(date="ottobre 2026", date_precision="mese")))

    def test_examined_without_date_is_declared_with_note(self):
        ok = run(date=None, date_precision=None, status="DICHIARATO", date_note="data non indicata nel documento incollato")
        self.assertEqual(ok, [])
        self.assertTrue(any("senza data" in e for e in run(date=None, date_precision=None)))
        self.assertTrue(any("senza data" in e for e in run(date=None, date_precision=None, status="DICHIARATO")))
        # mai «ricevuto, da confermare» per un documento letto: ricevuto non è esaminato
        self.assertTrue(any("examined true solo" in e for e in run(state="ricevuto", status="DA_CONFERMARE", date=None,
                                                                    date_precision=None)))

    def test_verified_after_as_of_rejected(self):
        self.assertTrue(any("VERIFICATO rifiutato" in e for e in run(date="2026-12-20", date_precision="giorno")))
        self.assertEqual(run(date="2026-12-20", date_precision="giorno", status="DA_CONFERMARE",
                             date_note="data del documento successiva alla data della scheda"), [])
        # data parziale: conta il primo giorno del periodo
        self.assertEqual(run(date="2026-12", date_precision="mese"), [])

    def test_not_provided_document_is_never_verified(self):
        self.assertTrue(any("VERIFICATO richiede" in e for e in run(state="mancante", ref=None, examined=False)))
        self.assertEqual(run(state="mancante", ref=None, examined=False, status="DICHIARATO", date="2026-11-01",
                             reference="Messaggio dell'utente: «libro soci del 2026-11-01, l'ho letto io»"), [])
        self.assertTrue(any("solo la data dichiarata" in e for e in run(state="mancante", ref=None, examined=False,
                                                                       status="MANCANTE", reference="msg")))


class Scan(unittest.TestCase):
    def test_negation_before_and_after(self):
        rx = C.re.compile(r"\bprobabilit[àa]\s+di\s+round\b|\branking\b", C.re.IGNORECASE)
        for ok in ("Nessuna probabilità di round", "Probabilità di round e ranking non forniti",
                   "Senza ranking degli investitori", "ranking escluso per regola della skill"):
            errors = []
            C.scan({"x": ok}, errors, set(), rx, "test")
            self.assertEqual(errors, [], ok)
        for bad in ("Probabilità di round alta", "Ecco il ranking"):
            errors = []
            C.scan({"x": bad}, errors, set(), rx, "test")
            self.assertTrue(errors, bad)
        errors = []
        C.scan({"refused_requests": [{"request": "fai un ranking"}]}, errors, {"ranking"}, rx, "test")
        self.assertEqual(errors, [])


class Outcome(unittest.TestCase):
    def check(self, outcome, has_result, data_missing, source_issue, gaps):
        errors = []
        doc = {"outcome": outcome, "outcome_reason": "motivo", "gaps": ["lacuna"]}
        exp = C.check_outcome(doc, errors, has_result, data_missing, source_issue, gaps)
        return exp, errors

    def test_precedence(self):
        self.assertEqual(self.check("BLOCCATO_DA_DATI", False, True, True, [])[0], "BLOCCATO_DA_DATI")
        self.assertEqual(self.check("BLOCCATO_DA_FONTI", False, False, True, [])[0], "BLOCCATO_DA_FONTI")
        self.assertEqual(self.check("PARZIALE", True, True, True, ["x"])[0], "PARZIALE")
        self.assertEqual(self.check("COMPLETO", True, False, False, [])[1], [])
        self.assertTrue(self.check("BLOCCATO_DA_FONTI", False, True, True, [])[1])
        self.assertTrue(self.check("COMPLETO", True, False, False, ["x"])[1])
        self.assertTrue(self.check("PARZIALE", True, False, False, [])[1])


if __name__ == "__main__":
    unittest.main()


class AttenuatedPhrases(unittest.TestCase):
    """Tema 10: frasi attenuate (a memoria, più o meno, circa) = DA_CONFERMARE, mai COMPLETO."""

    def test_attenuated_declared_rejected(self):
        for phrase in ("a memoria", "più o meno", "circa", "che io sappia", "credo"):
            errs = []
            C.check_attenuated({"status": "DICHIARATO", "reference": f"Messaggio dell'utente: {phrase} 5000 azioni"}, "SH-01", errs)
            self.assertTrue(errs, phrase)
        errs = []
        C.check_attenuated({"status": "DA_CONFERMARE", "reference": "a memoria 5000 azioni"}, "SH-01", errs)
        self.assertEqual(errs, [])

    def test_cap_table_attenuated_shares(self):
        import copy, json, pathlib
        from scripts.validate_cap_table import validate
        p = pathlib.Path(__file__).resolve().parents[1] / "vc-cap-table-simulator" / "references" / "example-cap-table.json"
        a = json.loads(p.read_text(encoding="utf-8"))
        h = a["shareholders"][2]; h["reference"] = "Dichiarazione del fondatore A, a memoria"
        self.assertTrue(any("forma attenuata" in e for e in validate(copy.deepcopy(a))))
