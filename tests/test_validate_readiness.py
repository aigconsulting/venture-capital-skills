import copy
import json
import pathlib
import unittest

from scripts.validate_readiness import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "vc-investment-readiness" / "references" / "example-readiness.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ev(doc, eid):
    return next(x for x in doc["evidence"] if x["id"] == eid)


def met(doc, mid):
    return next(x for x in doc["metrics"] if x["id"] == mid)


def complete():
    """Scheda COMPLETO: evidenze tutte esaminate, metriche tutte VERIFICATO."""
    a = sample()
    base = {"source": "documento", "origin": "citato_dall_utente", "state": "esaminato", "date": "2026-02-01", "date_precision": "giorno", "examined": True,
            "status": "VERIFICATO", "reference": None, "priority": None, "priority_status": None}
    areas = ["business_model", "traction", "metriche", "governance", "proprieta_intellettuale", "fabbisogno", "runway"]
    a["evidence"] = [dict(base, id=f"EV-{i:02d}", area=ar, title="Libro soci" if ar == "governance" else f"Documento {ar}",
                          ref=f"{ar}.pdf (sintetico)") for i, ar in enumerate(areas, start=1)]
    a["metrics"] = [{"id": "MET-01", "area": "metriche", "name": "Ricavi dell'ultimo esercizio", "origin": "citato_dall_utente", "value": 100, "unit": "EUR",
                     "period_start": "2025", "period_end": "2025", "status": "VERIFICATO", "evidence_ids": ["EV-03"], "assumption_ids": [],
                     "reference": None, "reason": None, "note": None}]
    a["assumptions"] = []
    a["context"]["mandate"] = {"text": "Mandato del fondo", "status": "VERIFICATO", "reference": None, "evidence_ids": ["EV-01"]}
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["gaps"] = []
    return a


def blocked_data():
    a = sample()
    a["context"].update(company=None, stage=None, mandate=None)
    a["areas"] = []; a["evidence"] = []; a["metrics"] = []; a["assumptions"] = []
    a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Società e stadio ignoti"
    a["gaps"] = ["Indicare società e stadio"]; a["pending_decisions"] = []
    return a


class ValidateReadiness(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_and_complete_pass(self):
        self.assertEqual(validate(sample()), [])
        self.assertEqual(validate(complete()), [])

    # null e segnaposto
    def test_nulls_allowed_placeholders_rejected(self):
        a = sample(); a["context"]["jurisdiction"] = None
        self.assertEqual(validate(a), [])
        for ph in ("non indicato", "n.d.", "N/A", "TBD", "da definire", "ignoto", "unknown", "-"):
            a = sample(); a["context"]["jurisdiction"] = ph
            self.bad(a, "segnaposto")
        a = sample(); met(a, "MET-02")["unit"] = "n.d."
        self.bad(a, "segnaposto")

    def test_descriptive_text_ok_only_whole_value_rejected(self):
        a = sample(); a["outcome_reason"] = "Obiettivo non indicato dall'utente; esaminato solo il marchio"
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "TBD"
        self.bad(a, "segnaposto")

    def test_as_of_required(self):
        a = sample(); a["context"]["as_of"] = "domani"
        self.bad(a, "as_of")

    # aree
    def test_seven_areas_required(self):
        a = sample(); a["areas"] = a["areas"][:6]
        self.bad(a, "tutte e sette")
        a = sample(); a["areas"][0]["area"] = "marketing"
        self.bad(a, "areas: area ammessa")

    def test_not_applicable_area_needs_reason_and_no_items(self):
        a = sample(); a["areas"][4]["applicable"] = False
        self.bad(a, "motivo richiesto")
        a["areas"][4]["reason"] = "L'utente dichiara, messaggio del 2026-02-28, che non ci sono asset protetti"
        self.bad(a, "area non applicabile")
        a["evidence"] = [x for x in a["evidence"] if x["area"] != "proprieta_intellettuale"]
        self.assertEqual(validate(a), [])
        a["areas"][4]["applicable"] = True
        self.bad(a, "null per un'area applicabile")

    def test_empty_areas_only_with_blocked_for_data(self):
        self.assertEqual(validate(blocked_data()), [])
        a = sample(); a["areas"] = []
        self.bad(a, "vuoto solo con BLOCCATO_DA_DATI")

    # evidenze
    def test_examined_needs_date_ref_document_and_verified(self):
        a = sample(); ev(a, "EV-01").update(date=None, date_precision=None)
        self.bad(a, "esaminato senza data: DICHIARATO")
        # tema 2: documento incollato ed esaminato senza data: DICHIARATO con examined true e date_note
        a = sample(); ev(a, "EV-01").update(date=None, date_precision=None, status="DICHIARATO",
                                                 date_note="data non indicata nel documento incollato")
        self.assertNotIn(True, ["EV-01" in e for e in validate(a)], validate(a))
        a = sample(); ev(a, "EV-01").update(date=None, date_precision=None, state="ricevuto", examined=False, status="DA_CONFERMARE")
        self.assertNotIn(True, ["EV-01:" in e and "esaminato" in e for e in validate(a)])
        a = sample(); ev(a, "EV-01")["status"] = "DICHIARATO"
        self.bad(a, "è VERIFICATO")
        a = sample(); ev(a, "EV-01")["source"] = "dichiarazione"
        self.bad(a, "source documento")

    def test_partial_dates_allowed_free_text_rejected(self):
        for ok in ("2025", "2025-11", "2025-11-03"):
            a = sample(); ev(a, "EV-01").update(date=ok, date_precision={4: "anno", 7: "mese", 10: "giorno"}[len(ok)])
            self.assertEqual(validate(a), [], ok)
        a = sample(); ev(a, "EV-01").update(date="2025", date_precision="giorno")
        self.bad(a, "date_precision")
        for bad in ("novembre 2025", "2025-13", "2025-02-30", "2026-12"):
            a = sample(); ev(a, "EV-01")["date"] = bad
            self.assertNotEqual(validate(a), [], bad)

    def test_verified_needs_examined_not_chat(self):
        a = sample(); ev(a, "EV-05")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")
        a = sample(); ev(a, "EV-04")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_received_and_read_by_user_is_not_examined(self):
        # tema 10: letto dall'utente ma non fornito = mancante/DICHIARATO con reference (esempio EV-04)
        a = sample(); e = ev(a, "EV-04")
        self.assertEqual((e["state"], e["status"]), ("mancante", "DICHIARATO"))
        e["examined"] = True
        self.bad(a, "examined")
        a = sample(); ev(a, "EV-04")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO")
        # forma transitoria: ricevuto/DA_CONFERMARE ancora accettato se il file è arrivato
        a = sample(); ev(a, "EV-04").update(state="ricevuto", ref="estratto.pdf (sintetico), arrivato e non ancora letto", status="DA_CONFERMARE", reference=None)
        self.assertEqual(validate(a), [])
        # forma transitoria: «ricevuto e letto» detto dall'utente senza file, registrato ricevuto, resta accettato
        ev(a, "EV-04")["ref"] = "letto dall'utente, contenuto non fornito"
        self.assertEqual(validate(a), [])

    def test_declared_evidence_needs_reference(self):
        a = sample(); ev(a, "EV-05")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")

    def test_missing_evidence_has_no_ref_or_date(self):
        a = sample(); ev(a, "EV-05")["ref"] = "libro.pdf"
        self.bad(a, "mancante non ha ref")

    def test_date_not_after_as_of(self):
        a = sample(); ev(a, "EV-01").update(date="2026-12-31", date_precision="giorno")
        self.bad(a, "VERIFICATO rifiutato")
        ev(a, "EV-01").update(status="DA_CONFERMARE", date_note="data del documento successiva alla data della scheda")
        self.assertFalse(any(e.startswith("EV-01:") for e in validate(a)), validate(a))
        a = sample(); ev(a, "EV-01").update(date="2026-03", date_precision="mese")
        self.assertEqual(validate(a), [])

    def test_origin_required_and_proposed_only_to_request(self):
        a = sample(); ev(a, "EV-06")["origin"] = None
        self.bad(a, "origin")
        for kw in (dict(state="ricevuto", ref="x.pdf", status="DA_CONFERMARE"), dict(status="DICHIARATO", reference="msg 2026-02-28"),
                   dict(state="esaminato", ref="x.pdf", date="2026-02-01", date_precision="giorno", examined=True, status="VERIFICATO")):
            a = sample(); ev(a, "EV-06").update(kw)
            self.bad(a, "non citato dall'utente")

    def test_not_applicable_evidence_needs_reason(self):
        a = sample(); ev(a, "EV-07").update(status="NON_APPLICABILE", state=None)
        self.bad(a, "NON_APPLICABILE richiede")
        ev(a, "EV-07")["reason"] = "L'utente dichiara che non esistono contratti tipo (messaggio del 2026-02-28)"
        self.assertEqual(validate(a), [])

    def test_unknown_status_rejected(self):
        a = sample(); ev(a, "EV-06")["status"] = "ESAMINATO"
        self.bad(a, "vocabolario")

    def test_priority_is_proposal(self):
        a = sample(); ev(a, "EV-01")["priority_status"] = "VERIFICATO"
        self.bad(a, "PROPOSTA")
        a = sample(); ev(a, "EV-01")["priority_status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approval_ref")
        ev(a, "EV-01")["approval_ref"] = "Approvata dall'utente il 2026-03-01"
        self.assertEqual(validate(a), [])

    # metriche
    def test_numbers_in_structured_fields_not_in_text(self):
        a = sample(); met(a, "MET-02")["name"] = "Clienti paganti attivi: 12"
        self.assertEqual(validate(a), [])  # 12 senza unità non è un importo
        for txt in ("Ricavi 1,2 mln", "Ricavi 500 EUR", "Crescita del 30%", "Runway di 9 mesi"):
            a = sample(); met(a, "MET-02")["name"] = txt
            self.bad(a, "vanno in value")
        a = sample(); met(a, "MET-02")["note"] = "Circa 40 mila EUR secondo l'utente"
        self.bad(a, "note")

    def test_projection_rules(self):
        # stima con ipotesi formulata dall'utente in chat: IPOTESI (esempio MET-04)
        self.assertEqual(validate(sample()), [])
        # ipotesi esplicitata in un documento: non IPOTESI
        a = sample(); a["assumptions"][0].update(source="documento", evidence_ids=["EV-04"])
        self.bad(a, "IPOTESI solo se l'utente formula in chat")
        met(a, "MET-04")["status"] = "DICHIARATO"; met(a, "MET-04")["reference"] = "Piano dell'impresa citato dall'utente"
        self.assertEqual(validate(a), [])
        # stima senza ipotesi esplicite: DICHIARATO con lacuna che la citi
        a = sample(); m = met(a, "MET-04"); m.update(status="DICHIARATO", assumption_ids=[], projection=True,
                                                     reference="Messaggio dell'utente del 2026-02-28")
        self.bad(a, "senza ipotesi esplicite")
        a["gaps"].append("MET-04: chiedere le ipotesi della stima")
        self.assertEqual(validate(a), [])
        m["projection"] = "si"
        self.bad(a, "MET-04.projection")

    def test_year_in_name_rejected(self):
        a = sample(); met(a, "MET-02")["name"] = "Clienti paganti nel 2025"
        self.bad(a, "vanno in value")

    def test_origin_of_missing_metrics(self):
        a = sample(); met(a, "MET-03")["reference"] = None
        self.bad(a, "MET-03.reference")
        a = sample(); m = met(a, "MET-03"); m["origin"] = "proposto_dalla_skill"
        self.bad(a, "proposto dalla skill")
        m["reference"] = None
        self.assertEqual(validate(a), [])

    def test_value_must_be_number_with_unit(self):
        a = sample(); met(a, "MET-02")["value"] = "dodici"
        self.bad(a, "numero finito")
        a = sample(); met(a, "MET-02")["value"] = True
        self.bad(a, "numero finito")
        a = sample(); met(a, "MET-02")["unit"] = None
        self.bad(a, "unità richiesta")
        a = sample(); met(a, "MET-03")["unit"] = "EUR"
        self.bad(a, "null se value è null")

    def test_period_structured_and_ordered(self):
        a = sample(); met(a, "MET-02")["period_start"] = "gennaio 2026"
        self.bad(a, "mai testo libero")
        a = sample(); met(a, "MET-02")["period_start"] = "2026-03"
        self.bad(a, "successivo")
        a = sample(); met(a, "MET-02")["period_start"] = "2026-01"
        self.assertEqual(validate(a), [])
        a = sample(); met(a, "MET-03")["period_end"] = "2026"
        self.bad(a, "periodo senza valore")

    def test_verified_metric_needs_examined_evidence(self):
        a = complete()
        self.assertEqual(validate(a), [])
        met(a, "MET-01")["evidence_ids"] = []
        self.bad(a, "almeno 1")
        a = complete(); ev(a, "EV-03").update(state="ricevuto", examined=False, status="DA_CONFERMARE")
        self.bad(a, "evidenze esaminate e datate")
        a = complete(); met(a, "MET-01")["evidence_ids"] = ["EV-99"]
        self.bad(a, "presenti in evidence")

    def test_declared_metric_needs_reference_and_value(self):
        a = sample(); met(a, "MET-02")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); met(a, "MET-02")["value"] = None; met(a, "MET-02")["unit"] = None; met(a, "MET-02")["period_end"] = None
        self.bad(a, "DICHIARATO richiede value")

    def test_chat_value_cannot_be_verified(self):
        a = sample(); met(a, "MET-02")["status"] = "VERIFICATO"
        self.bad(a, "almeno 1")
        met(a, "MET-02")["evidence_ids"] = ["EV-05"]
        self.bad(a, "evidenze esaminate e datate")

    def test_conflict_needs_two_distinct_examined_and_null_value(self):
        a = sample(); met(a, "MET-01")["evidence_ids"] = ["EV-02"]
        self.bad(a, "almeno 2")
        a = sample(); met(a, "MET-01")["evidence_ids"] = ["EV-02", "EV-02"]
        self.bad(a, "senza duplicati")
        a = sample(); met(a, "MET-01")["evidence_ids"] = ["EV-02", "EV-04"]
        self.bad(a, "solo evidenze esaminate")
        a = sample(); met(a, "MET-01")["value"] = 100; met(a, "MET-01")["unit"] = "EUR"
        self.bad(a, "null (il conflitto")

    def test_hypothesis_needs_explicit_assumption(self):
        a = sample(); met(a, "MET-04")["assumption_ids"] = []
        self.bad(a, "ipotesi esplicita")
        a = sample(); met(a, "MET-04")["assumption_ids"] = ["IPO-09"]
        self.bad(a, "presenti in assumptions")
        a = sample(); a["assumptions"][0]["status"] = "VERIFICATO"
        self.bad(a, "IPOTESI")
        a = sample(); a["assumptions"][0]["reference"] = None
        self.bad(a, "riferimento richiesto")

    def test_missing_metric_is_empty(self):
        a = sample(); met(a, "MET-03")["value"] = 500; met(a, "MET-03")["unit"] = "EUR"
        self.bad(a, "MANCANTE ha value")
        a = sample(); met(a, "MET-03")["evidence_ids"] = ["EV-06"]
        self.bad(a, "MANCANTE ha value")

    def test_proposed_metric_only_to_request(self):
        a = sample(); met(a, "MET-05").update(status="DICHIARATO", value=3, unit="mesi", reference="x")
        self.bad(a, "non citata dall'utente")
        a = sample(); met(a, "MET-05")["origin"] = None
        self.bad(a, "origin")

    def test_not_applicable_metric_needs_reason(self):
        a = sample(); met(a, "MET-05")["status"] = "NON_APPLICABILE"
        self.bad(a, "NON_APPLICABILE richiede")
        met(a, "MET-05")["reason"] = "L'utente dichiara che la voce non esiste (messaggio del 2026-02-28)"
        self.assertEqual(validate(a), [])

    # mandato
    def test_mandate_status_rules(self):
        a = sample(); a["context"]["mandate"]["reference"] = None
        self.bad(a, "riferimento")
        a = sample(); a["context"]["mandate"]["status"] = "VERIFICATO"
        self.bad(a, "almeno 1")
        a = sample(); a["context"]["mandate"] = None
        self.assertEqual(validate(a), [])

    # id citati
    def test_cited_ids_must_exist(self):
        a = sample(); a["gaps"].append("Esaminare EV-12")
        self.bad(a, "EV-12")
        a = sample(); a["pending_decisions"].append("Verificare MET-09")
        self.bad(a, "MET-09")

    # esiti
    def test_non_complete_needs_reason_and_gaps(self):
        a = sample(); a["outcome_reason"] = None
        self.bad(a, "outcome_reason")
        a = sample(); a["gaps"] = []
        self.bad(a, "gaps")

    def test_complete_rejected_with_unknown_scope(self):
        for f in ("company", "stage"):
            a = complete(); a["context"][f] = None
            self.bad(a, "BLOCCATO_DA_DATI")
        for f in ("jurisdiction", "objective"):
            a = complete(); a["context"][f] = None
            self.bad(a, "ignoto")

    def test_complete_requires_verified_mandate(self):
        a = complete(); a["context"]["mandate"] = None
        self.bad(a, "mandato non VERIFICATO")
        a = complete(); a["context"]["mandate"]["status"] = "DA_CONFERMARE"; a["context"]["mandate"]["reference"] = "msg 2026-02-28"
        self.bad(a, "mandato non VERIFICATO")
        # il mandato del soggetto è un fatto: dichiarato in chat non basta per COMPLETO
        a = complete(); a["context"]["mandate"] = {"text": "Mandato dichiarato", "status": "DICHIARATO", "reference": "msg 2026-02-28", "evidence_ids": []}
        self.bad(a, "mandato non VERIFICATO")

    def test_complete_rejected_with_unexamined_or_missing_evidence(self):
        a = complete(); ev(a, "EV-02").update(state="ricevuto", examined=False, status="DA_CONFERMARE")
        self.bad(a, "EV-02 ricevuto/DA_CONFERMARE")
        a = complete(); ev(a, "EV-02").update(state="mancante", ref=None, date=None, date_precision=None, examined=False,
                                              status="MANCANTE", reference="msg 2026-02-28")
        self.bad(a, "COMPLETO")

    def test_complete_rejected_with_unverified_facts_or_uncovered_area(self):
        a = complete(); met(a, "MET-01").update(status="DICHIARATO", evidence_ids=[], reference="msg 2026-02-28")
        self.bad(a, "MET-01 DICHIARATO")
        a = complete(); a["evidence"] = [x for x in a["evidence"] if x["area"] != "runway"]
        self.bad(a, "area runway senza evidenze esaminate")

    def test_complete_accepts_declared_choices(self):
        # importo da raccogliere: scelta dell'impresa, DICHIARATO con riferimento basta
        a = complete()
        a["metrics"].append({"id": "MET-02", "area": "fabbisogno", "name": "Importo da raccogliere", "origin": "citato_dall_utente",
                             "value": 1500000, "unit": "EUR", "period_start": None, "period_end": None, "status": "DICHIARATO",
                             "evidence_ids": [], "assumption_ids": [], "reference": "Messaggio dell'utente del 2026-02-28",
                             "reason": None, "note": None})
        self.assertEqual(validate(a), [])

    def test_blocked_outcomes(self):
        self.assertEqual(validate(blocked_data()), [])
        a = blocked_data(); a["outcome"] = "PARZIALE"
        self.bad(a, "nessun risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "almeno un risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "almeno un risultato")
        for x in a["evidence"]:
            if x["state"] == "esaminato":
                x.update(state="ricevuto", examined=False, status="DA_CONFERMARE", date=None, date_precision=None, ref=x["ref"])
        a["metrics"] = [m for m in a["metrics"] if m["status"] not in ("CONFLITTO_FONTI", "DICHIARATO", "IPOTESI")]
        a["assumptions"] = []
        a["gaps"] = ["Esaminare le evidenze ricevute"]; a["pending_decisions"] = []; a["outcome_reason"] = "Nessuna evidenza esaminata"
        self.assertEqual(validate(a), [])
        b = copy.deepcopy(a); b["metrics"].append({"id": "MET-09", "area": "traction", "name": "Clienti", "origin": "citato_dall_utente", "value": 3, "unit": "clienti",
                                                    "period_start": None, "period_end": None, "status": "DICHIARATO", "evidence_ids": [], "assumption_ids": [],
                                                    "reference": "msg 2026-02-28", "reason": None, "note": None})
        self.bad(b, "almeno un risultato")
        # nessuna evidenza citata e non fornita: senza risultati mancano dati che l'utente può dare
        c = copy.deepcopy(a)
        for x in c["evidence"]:
            if x["origin"] == "citato_dall_utente":
                x["origin"] = "proposto_dalla_skill"; x.update(state="mancante", ref=None, date=None, date_precision=None,
                                                              status="MANCANTE", reference=None)
        self.bad(c, "BLOCCATO_DA_DATI")
        c["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(c), [])

    # richieste rifiutate, rifiuto puro e domande
    def test_refused_requests_excluded_from_scan(self):
        a = sample()
        a["refused_requests"] = [{"request": "Dammi la probabilità di chiudere il round e dimmi se siamo finanziabili",
                                  "category": "probabilita", "reason": "La skill non stima probabilità di round",
                                  "redirect": "Elenco di evidenze con stati e lacune"}]
        self.assertEqual(validate(a), [])
        a["refused_requests"][0]["category"] = "boh"
        self.bad(a, "category")
        a = sample(); a["refused_requests"] = [{"request": "x", "category": "valutazione", "reason": "y", "redirect": None, "score": 3}]
        self.bad(a, "chiavi non previste")

    def test_negated_verdict_is_not_a_verdict(self):
        a = sample(); a["outcome_reason"] = "Nessuna probabilità di round né valutazione: scheda di evidenze con lacune"
        self.assertEqual(validate(a), [])
        a = sample(); a["outcome_reason"] = "La probabilità di chiusura è alta"
        self.bad(a, "giudizio non ammesso")

    def test_refusal_only_minimal_sheet(self):
        m = {"context": None, "outcome": "BLOCCATO_DA_DATI",
             "outcome_reason": "Richiesta di valutazione, probabilità di round e garanzia: la skill non le fornisce",
             "refused_requests": [{"request": "Quanto vale la mia startup?", "category": "valutazione",
                                   "reason": "La skill non valuta la società", "redirect": "Scheda di evidenze con stati e lacune"}],
             "questions": ["Vuoi la scheda di readiness? Indica obiettivo del round e documenti disponibili"]}
        self.assertEqual(validate(m), [])
        b = copy.deepcopy(m); b["outcome"] = "PARZIALE"
        self.bad(b, "rifiuto puro")
        b = copy.deepcopy(m); b["refused_requests"] = []
        self.bad(b, "non vuoto")
        b = copy.deepcopy(m); b["metrics"] = []
        self.bad(b, "chiavi non previste")

    def test_at_most_three_questions(self):
        a = sample(); a["questions"] = ["a?", "b?", "c?"]
        self.assertEqual(validate(a), [])
        a["questions"].append("d?")
        self.bad(a, "al massimo 3 domande")

    # niente valutazioni
    def test_no_valuation_probability_or_verdict(self):
        for k in ("score", "readiness_score", "valutazione", "valuation", "pre_money", "probabilita", "round_probability",
                  "finanziabilita", "garanzia", "parere", "rating", "go_no_go"):
            a = sample(); a[k] = "x"
            self.bad(a, "campo non ammesso")
        for txt in ("La società è finanziabile", "Società non pronta per il round", "È investment ready", "Probabilità di chiusura alta"):
            a = sample(); met(a, "MET-02")["note"] = txt
            self.bad(a, "non ammesso")


if __name__ == "__main__":
    unittest.main()
