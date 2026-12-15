"""Tema 6: dati dell'utente con un posto nella scheda (campi nuovi), casi ammessi e rifiutati."""
import copy
import json
import pathlib
import unittest

from scripts import validate_cap_table as cap
from scripts import validate_due_diligence as dd
from scripts import validate_pitch as pitch
from scripts import validate_readiness as rd
from scripts import validate_scouting as scout

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(skill, name):
    return copy.deepcopy(json.loads((ROOT / skill / "references" / name).read_text(encoding="utf-8")))


def find(items, key, value):
    return next(x for x in items if x.get(key) == value)


class Base(unittest.TestCase):
    def ok(self, validate, doc):
        self.assertEqual(validate(doc), [])

    def bad(self, validate, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")


class Scout(Base):
    def doc(self):
        return load("vc-investor-scout", "example-scouting.json")

    def test_context_objectives_and_instrument(self):
        a = self.doc(); a["context"].update(objectives=["primo round istituzionale"], instrument="equity")
        self.ok(scout.validate, a)
        a["context"]["instrument"] = ""
        self.bad(scout.validate, a, "context.instrument")
        a = self.doc(); a["context"]["objectives"] = "round"
        self.bad(scout.validate, a, "context.objectives")

    def test_type_non_noto_and_press_source(self):
        a = self.doc(); i = find(a["investors"], "id", "INV-02"); i["type"] = "non_noto"
        self.ok(scout.validate, a)
        a = self.doc(); s = find(a["investors"], "id", "INV-01")["sources"][0]
        s.update(kind="stampa", url="https://example.org/articolo")
        self.ok(scout.validate, a)
        s["url"] = "mailto:a@b.it"
        self.bad(scout.validate, a, "url pubblico")

    def test_direct_investment_false_is_not_compatible(self):
        a = self.doc(); i = find(a["investors"], "id", "INV-01"); i["mandate"]["direct_investment"] = False
        self.bad(scout.validate, a, "fit_overall")
        i["fit_overall"] = "non_compatibile"
        self.ok(scout.validate, a)
        i["mandate"]["direct_investment"] = "no"
        self.bad(scout.validate, a, "direct_investment")

    def test_ticket_conflicts(self):
        a = self.doc(); i = find(a["investors"], "id", "INV-01")
        i["mandate"]["ticket_conflicts"] = [
            {"value_text": "da 500 mila a 2 milioni", "source_ref": "sito del gestore", "date": "2026-02-20"},
            {"value_text": "da 1 milione", "source_ref": "articolo di stampa", "date": "2026-01"}]
        self.bad(scout.validate, a, "ticket_min e ticket_max null")
        i["mandate"].update(ticket_min=None, ticket_max=None)
        self.bad(scout.validate, a, "fit.ticket")
        i["fit"]["ticket"] = "non_noto"; i["fit_overall"] = "non_noto"; i["status"] = "DA_CONFERMARE"
        i["gaps"] = ["ticket in conflitto tra sito e stampa"]
        self.ok(scout.validate, a)
        i["mandate"]["ticket_conflicts"] = i["mandate"]["ticket_conflicts"][:1]
        self.bad(scout.validate, a, "ticket_conflicts")


class Pitch(Base):
    def doc(self):
        return load("vc-pitch-designer", "example-pitch.json")

    def data_claim(self, a):
        return next(c for c in a["claims"] if c["kind"] == "dato" and c["value"] is not None and c["status"] == "DICHIARATO")

    def test_unit_status(self):
        a = self.doc(); c = self.data_claim(a); c.update(unit=None, unit_status="non_indicata")
        self.ok(pitch.validate, a)
        c["unit"] = "EUR"
        self.bad(pitch.validate, a, "unit_status non_indicata")
        a = self.doc(); c = self.data_claim(a); c["unit"] = "valuta non indicata dall'utente"
        self.bad(pitch.validate, a, "non una frase")
        a = self.doc(); c = self.data_claim(a); c["unit_status"] = "forse"
        self.bad(pitch.validate, a, "unit_status")

    def test_competitor_name(self):
        a = self.doc(); comp = [c for c in a["claims"] if c["kind"] == "concorrente"]
        if comp:
            comp[0]["competitor_name"] = "Concorrente Alfa (dato sintetico)"
            self.ok(pitch.validate, a)
        a = self.doc(); self.data_claim(a)["competitor_name"] = "Alfa"
        self.bad(pitch.validate, a, "competitor_name")

    def test_objective_without_amounts_and_counterparty(self):
        a = self.doc(); a["context"]["objective"] = "round seed da 1,2 milioni di euro"
        self.bad(pitch.validate, a, "context.objective")
        a = self.doc(); a["context"]["objective"] = "round (importo non indicato dall'utente)"
        self.bad(pitch.validate, a, "descrive un dato ignoto")
        a = self.doc(); a["context"]["counterparty"] = {"name": "Fondo Demo (dato sintetico)", "reference": "Messaggio dell'utente"}
        self.ok(pitch.validate, a)

    def test_declared_zero(self):
        a = self.doc(); c = self.data_claim(a); c["value"] = 0
        self.ok(pitch.validate, a)   # zero detto dall'utente: DICHIARATO con riferimento, non MANCANTE


class Readiness(Base):
    def doc(self):
        return load("vc-investment-readiness", "example-readiness.json")

    def test_counterparty_and_objective(self):
        a = self.doc(); a["context"]["counterparty"] = {"name": "Fondo Demo (dato sintetico)", "reference": "Messaggio dell'utente del 2026-02-28"}
        self.ok(rd.validate, a)
        a["context"]["counterparty"] = "Fondo Demo"
        self.bad(rd.validate, a, "context.counterparty")
        a = self.doc(); a["context"]["objective"] = "round seed da 1,5 milioni"
        self.bad(rd.validate, a, "context.objective")

    def test_mandate_evidence_without_area(self):
        a = self.doc()
        e = copy.deepcopy(a["evidence"][0]); e.update(id="EV-09", area=None, title="Tesi del fondo (pagina incollata)")
        a["evidence"].append(e)
        self.bad(rd.validate, a, "EV-09.area")
        a["context"]["mandate"]["evidence_ids"] = ["EV-09"]
        self.assertFalse(any("EV-09.area" in x for x in rd.validate(a)))

    def test_conflict_keeps_period(self):
        a = self.doc(); m = next(m for m in a["metrics"] if m["status"] == "CONFLITTO_FONTI")
        m.update(period_start="2025", period_end="2025")
        self.ok(rd.validate, a)


class DueDiligence(Base):
    def doc(self):
        return load("vc-due-diligence-planner", "example-due-diligence.json")

    def test_counterparty_not_in_transaction_type(self):
        a = self.doc(); a["context"]["counterparty"] = {"name": "Fondo Demo", "reference": "Messaggio dell'utente"}
        self.ok(dd.validate, a)
        a["context"]["transaction_type"] = "ingresso di Fondo Demo"
        self.bad(dd.validate, a, "context.counterparty")


class CapTable(Base):
    def doc(self):
        return load("vc-cap-table-simulator", "example-cap-table.json")

    def test_declared_post_pct_and_round_date(self):
        a = self.doc(); a["shareholders"][0]["declared_post_pct"] = 0.48
        a["scenarios"][0]["round_date_text"] = "gennaio"
        self.ok(cap.validate, a)
        a["shareholders"][0]["declared_post_pct"] = 48
        self.bad(cap.validate, a, "declared_post_pct")

    def test_perimeter_details(self):
        a = self.doc(); k = next(iter(a["perimeter"]))
        a["perimeter"][k]["details"] = {"amount": 100000, "currency": "EUR", "date": None, "date_text": "l'anno scorso"}
        self.bad(cap.validate, a, "solo con value presenti")
        a["perimeter"][k].update(value="presenti", status="DICHIARATO", reference="Messaggio dell'utente", document_ids=None)
        for s in a["scenarios"]:
            s.update(status="NON_APPLICABILE", result=None)
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "SAFE presente: fuori modello"; a["gaps"] = ["SAFE fuori modello"]
        self.assertFalse(any("details" in e for e in cap.validate(a)), cap.validate(a))
        a["perimeter"][k]["details"]["date"] = "ieri"
        self.bad(cap.validate, a, "details.date")

    def test_shares_in_conflict_blocks_on_sources(self):
        a = self.doc()
        a["documents"].append({"id": "DOC-09", "ref": "Libro soci (seconda versione)", "kind": "libro_soci", "date": "2026-01-10",
                               "date_precision": "giorno", "examined": True})
        h = a["shareholders"][0]
        h.update(shares=None, status="CONFLITTO_FONTI", document_ids=["DOC-01", "DOC-09"], reference=None)
        for s in a["scenarios"]:
            s.update(status="MANCANTE", result=None)
        a["outcome"] = "BLOCCATO_DA_FONTI"; a["outcome_reason"] = "azioni di SH-01 in conflitto tra due documenti"
        a["gaps"] = ["SH-01 in conflitto"]
        self.assertEqual(cap.validate(a), [])
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(cap.validate, a, "BLOCCATO_DA_FONTI")
        a["outcome"] = "BLOCCATO_DA_FONTI"
        h["document_ids"] = ["DOC-01"]
        self.bad(cap.validate, a, "almeno due documenti esaminati")


if __name__ == "__main__":
    unittest.main()
