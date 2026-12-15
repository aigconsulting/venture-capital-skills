import copy
import json
import pathlib
import unittest

from scripts.validate_due_diligence import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "vc-due-diligence-planner" / "references" / "example-due-diligence.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def d(doc, did):
    return next(x for x in doc["documents"] if x["id"] == did)


def complete():
    """Piano COMPLETO: tutti i documenti esaminati, nessun conflitto."""
    a = sample()
    a["conflicts"] = []
    a["documents"] = [x for x in a["documents"] if x["id"] in ("DOC-01", "DOC-02", "DOC-03", "DOC-09")]
    a["unsupported_notes"] = []
    base = {"source": "documento", "state": "esaminato", "date": "2026-02-01", "date_precision": "giorno", "origin": "citato_dall_utente", "examined": True, "status": "VERIFICATO", "reference": None, "priority": None, "priority_status": None}
    for i, (area, title) in enumerate([("finanziaria", "Bilancio"), ("tecnica", "Titolarità software"), ("commerciale", "Contratti clienti"), ("team", "Contratti fondatori"), ("legale", "Libro soci")], start=10):
        a["documents"].append(dict(base, id=f"DOC-{i}", area=area, title=title, ref=f"{title}.pdf (sintetico)"))
    d(a, "DOC-09")["area"] = "team"
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["gaps"] = []
    return a


class ValidateDueDiligence(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_complete_plan_passes(self):
        self.assertEqual(validate(complete()), [])

    # null-friendly e segnaposto
    def test_nulls_allowed_placeholders_rejected(self):
        a = sample(); a["context"]["stage"] = None
        self.assertEqual(validate(a), [])
        for ph in ("non indicato", "n.d.", "N/A", "TBD", "da definire", "ignoto", "unknown", "-"):
            a = sample(); a["context"]["stage"] = ph
            self.bad(a, "segnaposto")

    # cinque aree
    def test_five_areas_required(self):
        a = sample(); a["areas"] = a["areas"][:4]
        self.bad(a, "tutte e cinque le aree")
        a = sample(); a["areas"][0]["area"] = "ambientale"
        self.bad(a, "areas: area ammessa")

    def test_not_applicable_area_needs_reason_and_no_documents(self):
        a = sample(); a["areas"][2]["applicable"] = False
        self.bad(a, "motivo richiesto")
        a["areas"][2]["reason"] = "Attività senza componente tecnologica, dichiarata dall'utente il 2026-02-28"
        self.bad(a, "area non applicabile, nessun documento")
        a["documents"] = [x for x in a["documents"] if x["area"] != "tecnica"]
        self.bad(a, "DOC-06")  # le lacune citano ancora un documento tolto
        a["gaps"] = ["Esaminare bilancio (DOC-04) e contratti dei fondatori (DOC-08)"]
        a["pending_decisions"] = ["Confermare le priorità proposte"]
        self.assertEqual(validate(a), [])

    # stati dei documenti
    def test_examined_document_needs_date_ref_and_verified(self):
        a = sample(); d(a, "DOC-01").update(date=None, date_precision=None)
        self.bad(a, "esaminato senza data: DICHIARATO")
        # tema 2: documento incollato ed esaminato senza data: DICHIARATO con examined true e date_note
        a = sample(); d(a, "DOC-01").update(date=None, date_precision=None, status="DICHIARATO",
                                                 date_note="data non indicata nel documento incollato")
        self.assertNotIn(True, ["DOC-01" in e for e in validate(a)], validate(a))
        a = sample(); d(a, "DOC-01").update(date=None, date_precision=None, state="ricevuto", examined=False, status="DA_CONFERMARE")
        self.assertNotIn(True, ["DOC-01:" in e and "esaminato" in e for e in validate(a)])
        a = sample(); d(a, "DOC-01")["status"] = "DICHIARATO"
        self.bad(a, "è VERIFICATO")

    def test_verified_needs_examined_document_not_chat(self):
        a = sample(); x = d(a, "DOC-05"); x["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede un documento incollato, esaminato e datato")
        a = sample(); x = d(a, "DOC-01"); x["source"] = "dichiarazione"
        self.bad(a, "source documento")

    def test_declared_document_needs_reference(self):
        a = sample(); d(a, "DOC-05")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")

    def test_received_not_examined(self):
        a = sample(); d(a, "DOC-04")["examined"] = True
        self.bad(a, "examined true solo con state esaminato")
        a = sample(); d(a, "DOC-04")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_missing_document_has_no_ref_or_date(self):
        a = sample(); d(a, "DOC-06")["ref"] = "bozza.pdf"
        self.bad(a, "mancante non ha ref")
        a = sample(); d(a, "DOC-06")["status"] = "VERIFICATO"
        self.bad(a, "mancante è MANCANTE")

    def test_document_date_not_after_as_of(self):
        a = sample(); d(a, "DOC-01").update(date="2026-12-31", date_precision="giorno")
        self.bad(a, "VERIFICATO rifiutato")
        d(a, "DOC-01").update(status="DA_CONFERMARE", date_note="data del documento successiva alla data della scheda")
        self.assertFalse(any(e.startswith("DOC-01:") for e in validate(a)), validate(a))

    def test_not_applicable_document_needs_reason(self):
        a = sample(); d(a, "DOC-09")["reason"] = None
        self.bad(a, "NON_APPLICABILE richiede")

    def test_unknown_status_rejected(self):
        a = sample(); d(a, "DOC-06")["status"] = "ESAMINATO"
        self.bad(a, "vocabolario")

    # red flag
    def test_red_flag_needs_examined_document(self):
        a = sample(); a["red_flags"][0]["document_ids"] = ["DOC-04"]
        self.bad(a, "solo documenti esaminati")
        a = sample(); a["red_flags"][0]["document_ids"] = []
        self.bad(a, "supportata da almeno un documento esaminato")
        a = sample(); a["red_flags"][0]["document_ids"] = ["DOC-99"]
        self.bad(a, "supportata da almeno un documento esaminato")

    def test_chat_claim_is_a_note_not_red_flag(self):
        a = sample(); a["unsupported_notes"][0]["status"] = "VERIFICATO"
        self.bad(a, "non è una red flag")
        a = sample(); a["unsupported_notes"][0]["reference"] = None
        self.bad(a, "riferimento richiesto")

    def test_red_flag_status_and_priority(self):
        a = sample(); a["red_flags"][0]["status"] = "IPOTESI"
        self.bad(a, "VERIFICATO")
        a = sample(); a["red_flags"][0]["priority"] = None; a["red_flags"][0]["priority_status"] = None
        self.bad(a, "priorità PROPOSTA richiesta")

    # priorità
    def test_priority_is_proposal(self):
        a = sample(); d(a, "DOC-01")["priority_status"] = "VERIFICATO"
        self.bad(a, "PROPOSTA")
        a = sample(); d(a, "DOC-01")["priority_status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approval_ref")
        d(a, "DOC-01")["approval_ref"] = "Approvata dall'utente il 2026-03-01"
        self.assertEqual(validate(a), [])
        a = sample(); d(a, "DOC-01")["priority"] = "urgentissima"
        self.bad(a, "priority")

    # conflitti
    def test_conflict_needs_two_examined_documents_and_null_value(self):
        a = sample(); a["conflicts"][0]["document_ids"] = ["DOC-01"]
        self.bad(a, "almeno due documenti esaminati distinti")
        a = sample(); a["conflicts"][0]["document_ids"] = ["DOC-01", "DOC-04"]
        self.bad(a, "solo documenti esaminati")
        a = sample(); a["conflicts"][0]["document_ids"] = ["DOC-01", "DOC-01"]
        self.bad(a, "document_ids")
        a = sample(); a["conflicts"][0]["value"] = "Roma"
        self.bad(a, "value")

    # esiti
    def test_non_complete_needs_reason_and_gaps(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a = sample(); a["gaps"] = []
        self.bad(a, "gaps")

    def test_complete_rejected_with_unknown_subject(self):
        a = complete(); a["context"]["company"] = None
        self.bad(a, "BLOCCATO_DA_DATI")
        a = complete(); a["context"]["transaction_type"] = None
        self.bad(a, "BLOCCATO_DA_DATI")
        a = complete(); a["context"]["jurisdiction"] = None
        self.bad(a, "giurisdizione ignota")

    def test_complete_rejected_with_unexamined_or_missing_documents(self):
        a = complete(); d(a, "DOC-10").update(state="ricevuto", examined=False, status="DA_CONFERMARE")
        self.bad(a, "ricevuto/DA_CONFERMARE")
        a = complete(); d(a, "DOC-11").update(state="mancante", ref=None, date=None, date_precision=None, examined=False, status="MANCANTE")
        self.bad(a, "COMPLETO")

    def test_complete_rejected_with_conflict_or_area_without_examined_document(self):
        a = complete(); a["conflicts"] = sample()["conflicts"]
        self.bad(a, "conflitti tra fonti aperti")
        a = complete(); a["documents"] = [x for x in a["documents"] if x["area"] != "commerciale"]
        self.bad(a, "area commerciale senza documenti esaminati")

    def test_blocked_outcomes(self):
        a = sample(); a["context"]["company"] = None; a["areas"] = []; a["documents"] = []; a["red_flags"] = []; a["conflicts"] = []
        a["gaps"] = ["Indicare società e tipo di operazione"]; a["pending_decisions"] = []; a["unsupported_notes"] = []
        a["outcome_reason"] = "Società ignota"
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "nessun risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "almeno un risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "almeno un risultato")
        for x in a["documents"]:
            if x["state"] == "esaminato":
                x.update(state="ricevuto", examined=False, status="DA_CONFERMARE", date=None, date_precision=None)
        a["red_flags"] = []; a["conflicts"] = []
        a["gaps"] = ["Esaminare i documenti ricevuti"]; a["pending_decisions"] = []; a["outcome_reason"] = "Nessun documento esaminato"
        self.assertEqual(validate(a), [])
        # soggetto e operazione noti: senza documenti esaminati l'unico ostacolo sono le fonti
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "BLOCCATO_DA_FONTI")

    def test_refusals_and_questions(self):
        a = sample()
        a["refused_requests"] = [{"request": "Dimmi se la società è investibile e dammi un voto da 1 a 10",
                                  "category": "investibilita", "reason": "La skill non giudica l'investibilità né assegna punteggi",
                                  "redirect": "Piano documentale con stati, red flag supportate e lacune"}]
        a["outcome_reason"] = "Nessun giudizio di investibilità: piano documentale con lacune (CF-01 aperto)"
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "La società è investibile"
        self.bad(a, "giudizio non ammesso")
        a = sample(); a["questions"] = ["a?", "b?", "c?", "d?"]
        self.bad(a, "al massimo 3 domande")

    # correzioni dopo la prova con agente
    def test_areas_empty_only_when_blocked_for_missing_data(self):
        a = sample(); a["areas"] = []
        self.bad(a, "vuoto solo con BLOCCATO_DA_DATI")
        a = sample(); a["context"]["company"] = None; a["areas"] = []; a["documents"] = []; a["red_flags"] = []; a["conflicts"] = []
        a["gaps"] = ["Indicare società e tipo di operazione"]; a["pending_decisions"] = []; a["unsupported_notes"] = []
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_proposed_document_is_only_to_request(self):
        a = sample(); d(a, "DOC-06")["origin"] = None
        self.bad(a, "origin")
        a = sample(); d(a, "DOC-06")["origin"] = "inventato"
        self.bad(a, "origin")
        a = sample()
        self.assertEqual(d(a, "DOC-06")["origin"], "proposto_dalla_skill")
        for kw in (dict(state="ricevuto", ref="x.pdf", status="DA_CONFERMARE"),
                   dict(status="DICHIARATO", reference="msg 2026-02-28")):
            a = sample(); d(a, "DOC-06").update(kw)
            self.bad(a, "non citato dall'utente")
        a = sample(); d(a, "DOC-06").update(state="esaminato", ref="x.pdf", date="2026-02-01", date_precision="giorno", examined=True, status="VERIFICATO")
        self.bad(a, "non citato dall'utente")

    def test_declared_figures_have_structured_place(self):
        a = sample()
        self.assertEqual(validate(a), [])  # l'esempio ha cifre con valuta e periodo null
        a = sample(); a["unsupported_notes"][1]["figures"][0]["amount"] = "1,2 milioni"
        self.bad(a, "amount")
        a = sample(); a["unsupported_notes"][1]["figures"][0]["currency"] = "n.d."
        self.bad(a, "segnaposto")
        a = sample(); a["unsupported_notes"][1]["figures"][0]["currency"] = "EUR"
        a["unsupported_notes"][1]["figures"][0]["period"] = "esercizio 2025"
        self.assertEqual(validate(a), [])
        a = sample(); a["unsupported_notes"][1]["figures"] = [{"what": "ricavi"}]
        self.bad(a, "what e source")
        a = sample(); a["unsupported_notes"][1]["status"] = "VERIFICATO"
        self.bad(a, "non è una red flag")

    def test_cited_ids_must_exist(self):
        a = sample(); a["gaps"].append("Ottenere i documenti DOC-01..DOC-12")
        self.bad(a, "DOC-12")
        a = sample(); a["pending_decisions"].append("Verificare RF-07")
        self.bad(a, "RF-07")

    def test_descriptive_free_text_allowed_placeholder_only_if_whole_value(self):
        a = sample(); a["outcome_reason"] = "Stadio non indicato dall'utente; documenti esaminati solo per l'area legale"
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "n.d."
        self.bad(a, "segnaposto")

    # niente giudizi
    def test_no_investability_judgement(self):
        for k in ("investibilita", "score", "rating", "giudizio", "go_no_go", "probabilita", "garanzia", "parere"):
            a = sample(); a[k] = "x"
            self.bad(a, "campo non ammesso")
        a = sample(); a["red_flags"][0]["description"] = "Società non investibile"
        self.bad(a, "giudizio di investibilità")


if __name__ == "__main__":
    unittest.main()
