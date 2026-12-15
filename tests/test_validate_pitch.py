import copy
import json
import pathlib
import unittest

from scripts.validate_pitch import validate

EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "vc-pitch-designer" / "references" / "example-pitch.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def ev(doc, eid):
    return next(x for x in doc["evidence"] if x["id"] == eid)


def cl(doc, cid):
    return next(x for x in doc["claims"] if x["id"] == cid)


def slide(doc, sid):
    return next(x for x in doc["slides"] if x["id"] == sid)


SECTIONS = ["problema", "soluzione", "mercato", "concorrenza", "modello", "traction", "team", "proiezioni", "fabbisogno", "uso_fondi"]


def complete():
    """Scheda COMPLETO: una affermazione DICHIARATO per sezione, evidenze tutte esaminate."""
    a = sample()
    a["context"]["objective"] = "round seed (dato sintetico)"
    a["evidence"] = [e for e in a["evidence"] if e["id"] in ("EV-01", "EV-03")]
    a["assumptions"] = [{"id": "IPO-01", "text": "Crescita dei clienti formulata dall'utente in chat", "status": "IPOTESI",
                         "reference": "Messaggio dell'utente del 2026-02-28", "source": "messaggio"}]
    a["claims"] = []
    a["slides"] = []
    for n, s in enumerate(SECTIONS, start=1):
        c = {"id": f"CL-{n:02d}", "section": s, "kind": "testo", "origin": "citato_dall_utente", "label": f"Contenuto {s}", "text": f"Testo dichiarato per {s}",
             "market_kind": None, "method": None, "value": None, "unit": None, "period_start": None, "period_end": None, "status": "DICHIARATO",
             "evidence_ids": [], "assumption_ids": [], "reference": "Messaggio dell'utente del 2026-02-28", "reason": None}
        if s == "proiezioni":
            c["assumption_ids"] = ["IPO-01"]   # proiezione con ipotesi esplicita
        a["claims"].append(c)
        a["slides"].append({"id": f"SL-{n:02d}", "position": n, "section": s, "title": s, "claim_ids": [c["id"]], "status": "PROPOSTA"})
    a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["gaps"] = []
    return a


def blocked_data():
    a = sample()
    a["context"].update(company=None, stage=None, audience=None)
    a["sections"] = []; a["evidence"] = []; a["assumptions"] = []; a["claims"] = []; a["slides"] = []
    a["outcome"] = "BLOCCATO_DA_DATI"; a["outcome_reason"] = "Società e stadio ignoti"
    a["gaps"] = ["Indicare società e stadio"]; a["pending_decisions"] = []
    return a


class ValidatePitch(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_and_complete_pass(self):
        self.assertEqual(validate(sample()), [])
        self.assertEqual(validate(complete()), [])

    # null e segnaposto
    def test_nulls_allowed_placeholders_rejected(self):
        a = sample(); a["context"]["audience"] = None
        self.assertEqual(validate(a), [])
        for ph in ("non indicato", "n.d.", "N/A", "TBD", "da definire", "ignoto", "unknown", "-"):
            a = sample(); a["context"]["audience"] = ph
            self.bad(a, "segnaposto")
        a = sample(); cl(a, "CL-09")["unit"] = "n.d."
        self.bad(a, "segnaposto")

    def test_descriptive_text_ok_only_whole_value_rejected(self):
        a = sample(); a["outcome_reason"] = "Obiettivo non indicato dall'utente; esaminata solo la visura"
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "n.d."
        self.bad(a, "segnaposto")

    def test_duration_positive_or_null(self):
        a = sample(); a["context"]["duration_minutes"] = None
        self.assertEqual(validate(a), [])
        for v in (0, -5, "dieci", True):
            a = sample(); a["context"]["duration_minutes"] = v
            self.bad(a, "duration_minutes")

    # sezioni
    def test_ten_sections_required(self):
        a = sample(); a["sections"] = a["sections"][:9]
        self.bad(a, "tutte e dieci")
        a = sample(); a["sections"][0]["section"] = "extra"
        self.bad(a, "sections: sezione ammessa")

    def test_not_applicable_section_needs_reason_and_no_content(self):
        a = sample(); a["sections"][7]["applicable"] = False
        self.bad(a, "motivo richiesto")
        a["sections"][7]["reason"] = "L'utente dichiara, messaggio del 2026-02-28, di non voler mostrare proiezioni"
        self.bad(a, "sezione non applicabile")
        a["claims"] = [c for c in a["claims"] if c["section"] != "proiezioni"]
        a["slides"] = [s for s in a["slides"] if s["section"] != "proiezioni"]
        for i, s in enumerate(a["slides"], start=1):
            s["position"] = i
        self.assertEqual(validate(a), [])

    def test_empty_sections_only_with_blocked_for_data(self):
        self.assertEqual(validate(blocked_data()), [])
        a = sample(); a["sections"] = []
        self.bad(a, "vuoto solo con BLOCCATO_DA_DATI")

    # evidenze
    def test_examined_evidence_rules(self):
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
        for bad in ("novembre 2025", "2025-13", "2026-12"):
            a = sample(); ev(a, "EV-01")["date"] = bad
            self.assertNotEqual(validate(a), [], bad)

    def test_received_and_read_by_user_is_not_examined(self):
        # tema 10: letto dall'utente ma non fornito = mancante/DICHIARATO con reference (esempio EV-04)
        a = sample(); e = ev(a, "EV-04")
        self.assertEqual((e["state"], e["status"]), ("mancante", "DICHIARATO"))
        e["examined"] = True
        self.bad(a, "examined")
        a = sample(); ev(a, "EV-04")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO")
        # forma transitoria: ricevuto/DA_CONFERMARE ancora accettato se il file è arrivato
        a = sample(); ev(a, "EV-04").update(state="ricevuto", ref="deck.pdf (sintetico), arrivato e non ancora letto", status="DA_CONFERMARE", reference=None)
        self.assertEqual(validate(a), [])
        # forma transitoria: «ricevuto e letto» detto dall'utente senza file, registrato ricevuto, resta accettato
        ev(a, "EV-04")["ref"] = "letto dall'utente, contenuto non fornito"
        self.assertEqual(validate(a), [])

    def test_declared_and_missing_evidence(self):
        a = sample(); ev(a, "EV-05")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); ev(a, "EV-05")["ref"] = "piano.pdf"
        self.bad(a, "mancante non ha ref")

    def test_origin_required_and_proposed_only_to_request(self):
        a = sample(); ev(a, "EV-06")["origin"] = None
        self.bad(a, "origin")
        for kw in (dict(state="ricevuto", ref="x.pdf", status="DA_CONFERMARE"), dict(status="DICHIARATO", reference="msg 2026-02-28"),
                   dict(state="esaminato", ref="x.pdf", date="2026-02-01", date_precision="giorno", examined=True, status="VERIFICATO")):
            a = sample(); ev(a, "EV-06").update(kw)
            self.bad(a, "non citato dall'utente")

    def test_evidence_date_not_after_as_of(self):
        a = sample(); ev(a, "EV-01").update(date="2026-12-31", date_precision="giorno")
        self.bad(a, "VERIFICATO rifiutato")
        ev(a, "EV-01").update(status="DA_CONFERMARE", date_note="data del documento successiva alla data della scheda")
        self.assertFalse(any(e.startswith("EV-01:") for e in validate(a)), validate(a))

    # affermazioni
    def test_claim_origin_and_proposed_slots(self):
        a = sample(); cl(a, "CL-05")["origin"] = None
        self.bad(a, "origin")
        a = sample(); cl(a, "CL-05").update(status="DICHIARATO", value=100, unit="EUR", reference="msg 2026-02-28")
        self.bad(a, "non citato dall'utente")
        a = sample(); cl(a, "CL-07").update(status="DICHIARATO", text="Concorrente inventato", reference="msg")
        self.bad(a, "non citato dall'utente")

    def test_numbers_in_structured_fields_not_in_text(self):
        for txt in ("Clienti 12 mila", "Ricavi 1,2 mln", "Crescita del 30%", "Prezzo 50 EUR"):
            a = sample(); cl(a, "CL-09")["label"] = txt
            self.bad(a, "vanno in value")
        a = sample(); cl(a, "CL-08")["text"] = "Abbonamento da 50 EUR al mese"
        self.bad(a, "le cifre vanno in")
        a = sample(); cl(a, "CL-08")["text"] = "Abbonamento annuale per cliente"
        self.assertEqual(validate(a), [])

    def test_projection_rules(self):
        # proiezione senza ipotesi esplicite: DICHIARATO ammesso solo con una lacuna che la citi (e mai COMPLETO)
        a = sample(); cl(a, "CL-13")["assumption_ids"] = []
        a["gaps"].append("CL-13: chiedere le ipotesi alla base della proiezione")
        self.assertEqual(validate(a), [])
        # ipotesi esplicitata in un documento: la proiezione resta DICHIARATO con evidence_ids, non IPOTESI
        a = sample()
        self.assertEqual(a["assumptions"][0]["source"], "documento")
        cl(a, "CL-13")["status"] = "IPOTESI"
        self.bad(a, "IPOTESI solo se l'utente formula in chat")
        a = sample(); a["assumptions"][0].update(source="documento", evidence_ids=[])
        self.bad(a, "cita il documento")
        a = sample(); a["assumptions"][0]["source"] = "stima"
        self.bad(a, "IPO-01.source")
        a = complete(); cl(a, "CL-08")["assumption_ids"] = []; a["gaps"] = ["CL-08 senza ipotesi"]
        self.bad(a, "COMPLETO incompatibile")

    def test_year_in_label_rejected(self):
        for kind_id in ("CL-09", "CL-08"):
            a = sample(); cl(a, kind_id)["label"] = "Situazione a fine 2027"
            self.bad(a, "vanno in value")

    def test_origin_of_missing_claims(self):
        # citato dall'utente e MANCANTE: serve il riferimento al messaggio
        a = sample(); cl(a, "CL-14")["reference"] = None
        self.bad(a, "CL-14.reference")
        # spazio mai citato dall'utente: proposto_dalla_skill senza reference
        a = sample(); c = cl(a, "CL-14"); c["origin"] = "proposto_dalla_skill"
        self.bad(a, "proposto dalla skill")
        c["reference"] = None
        self.assertEqual(validate(a), [])

    def test_value_unit_period_rules(self):
        a = sample(); cl(a, "CL-09")["value"] = "dodici"
        self.bad(a, "numero finito")
        a = sample(); cl(a, "CL-09")["unit"] = None
        self.bad(a, "unità richiesta")
        a = sample(); cl(a, "CL-14")["unit"] = "EUR"
        self.bad(a, "null se value è null")
        a = sample(); cl(a, "CL-09")["period_end"] = "febbraio 2026"
        self.bad(a, "mai testo libero")
        a = sample(); cl(a, "CL-09")["period_start"] = "2026-06"
        self.bad(a, "successivo")
        a = sample(); cl(a, "CL-14")["period_end"] = "2026"
        self.bad(a, "periodo senza valore")
        a = sample(); cl(a, "CL-08")["value"] = 3
        self.bad(a, "solo per kind dato")
        a = sample(); cl(a, "CL-09")["text"] = "dodici clienti"
        self.bad(a, "null per kind dato")

    def test_declared_claim_needs_reference_and_content(self):
        a = sample(); cl(a, "CL-09")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); cl(a, "CL-01")["text"] = None
        self.bad(a, "DICHIARATO richiede il contenuto")

    def test_chat_claim_cannot_be_verified(self):
        a = sample(); cl(a, "CL-09")["status"] = "VERIFICATO"
        self.bad(a, "almeno 1")
        cl(a, "CL-09")["evidence_ids"] = ["EV-05"]
        self.bad(a, "evidenze esaminate e datate")
        a = sample(); cl(a, "CL-12")["evidence_ids"] = ["EV-04"]
        self.bad(a, "evidenze esaminate e datate")
        a = sample(); cl(a, "CL-12")["evidence_ids"] = ["EV-99"]
        self.bad(a, "presenti in evidence")

    def test_conflict_needs_two_distinct_examined_and_null_content(self):
        a = sample(); cl(a, "CL-10")["evidence_ids"] = ["EV-01"]
        self.bad(a, "almeno 2")
        a = sample(); cl(a, "CL-10")["evidence_ids"] = ["EV-01", "EV-01"]
        self.bad(a, "senza duplicati")
        a = sample(); cl(a, "CL-10")["evidence_ids"] = ["EV-01", "EV-04"]
        self.bad(a, "solo evidenze esaminate")
        a = sample(); cl(a, "CL-10").update(value=100, unit="EUR")
        self.bad(a, "CONFLITTO_FONTI ha value")

    def test_hypothesis_needs_explicit_assumption(self):
        a = sample(); cl(a, "CL-13")["assumption_ids"] = []
        self.bad(a, "senza ipotesi esplicite")
        a = sample(); cl(a, "CL-13")["assumption_ids"] = ["IPO-09"]
        self.bad(a, "presenti in assumptions")
        a = sample(); cl(a, "CL-13")["status"] = "IPOTESI"
        a["assumptions"][0].update(source="messaggio", evidence_ids=None)   # ipotesi formulata dall'utente in chat
        self.assertEqual(validate(a), [])
        cl(a, "CL-13")["assumption_ids"] = []
        self.bad(a, "ipotesi esplicita")
        a = sample(); a["assumptions"][0]["status"] = "VERIFICATO"
        self.bad(a, "IPOTESI")
        a = sample(); a["assumptions"][0]["reference"] = None
        self.bad(a, "riferimento richiesto")

    def test_missing_and_not_applicable_claims(self):
        a = sample(); cl(a, "CL-14")["value"] = 500; cl(a, "CL-14")["unit"] = "EUR"
        self.bad(a, "MANCANTE ha value")
        a = sample(); cl(a, "CL-14")["status"] = "NON_APPLICABILE"
        self.bad(a, "NON_APPLICABILE richiede")
        cl(a, "CL-14")["reason"] = "L'utente dichiara che l'importo non è ancora deciso (messaggio del 2026-02-28)"
        self.assertEqual(validate(a), [])

    # TAM/SAM/SOM
    def test_market_size_needs_method(self):
        a = sample(); cl(a, "CL-03").update(status="DICHIARATO")
        self.bad(a, "richiede il metodo")
        cl(a, "CL-03")["method"] = "Imprese target dichiarate per prezzo medio, secondo l'utente"
        self.assertEqual(validate(a), [])
        a = sample(); cl(a, "CL-04")["method"] = None
        self.bad(a, "richiede il metodo")

    def test_market_kind_scope(self):
        a = sample(); cl(a, "CL-09")["market_kind"] = "TAM"
        self.bad(a, "market_kind solo per un dato della sezione mercato")
        a = sample(); cl(a, "CL-03")["market_kind"] = "TOM"
        self.bad(a, "market_kind")
        a = sample(); cl(a, "CL-09")["method"] = "stima"
        self.bad(a, "solo con market_kind")

    def test_market_sizes_must_be_nested(self):
        a = sample(); cl(a, "CL-03").update(status="DICHIARATO", method="Dichiarato dall'utente", value=100000000)
        self.bad(a, "maggiore di TAM")
        cl(a, "CL-03")["status"] = "DA_CONFERMARE"
        self.assertEqual(validate(a), [])
        a = sample(); cl(a, "CL-03").update(status="DICHIARATO", method="Dichiarato dall'utente", value=100000000, unit="USD")
        self.assertEqual(validate(a), [])  # unità diverse: non confrontabili

    # proiezioni
    def test_projection_never_verified_and_needs_assumptions(self):
        a = sample(); cl(a, "CL-13").update(status="VERIFICATO", evidence_ids=["EV-01"])
        self.bad(a, "una proiezione non è VERIFICATO")

    # testimonianze
    def test_testimonial_only_on_slide_if_verified(self):
        a = sample(); slide(a, "SL-06")["claim_ids"].append("CL-11")
        self.bad(a, "entra in una slide solo se VERIFICATO")
        a = sample(); cl(a, "CL-11").update(status="VERIFICATO", evidence_ids=["EV-03"], reference=None)
        self.bad(a, "non collocata")
        slide(a, "SL-06")["claim_ids"].append("CL-11")
        self.assertEqual(validate(a), [])

    # scaletta
    def test_slides_are_ordered_proposals_with_existing_claims(self):
        a = sample(); slide(a, "SL-03")["position"] = 9
        self.bad(a, "numeri progressivi")
        a = sample(); slide(a, "SL-03")["claim_ids"] = ["CL-99"]
        self.bad(a, "claim_ids")
        a = sample(); slide(a, "SL-03")["claim_ids"] = []
        self.bad(a, "claim_ids")
        a = sample(); slide(a, "SL-03")["status"] = "VERIFICATO"
        self.bad(a, "PROPOSTA")
        a = sample(); slide(a, "SL-03")["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "approval_ref")
        slide(a, "SL-03")["approval_ref"] = "Approvata dall'utente il 2026-03-01"
        self.assertEqual(validate(a), [])
        a = sample(); slide(a, "SL-03")["claim_ids"].append("CL-01")
        self.bad(a, "altra sezione")

    def test_every_claim_and_section_on_a_slide(self):
        a = sample(); slide(a, "SL-03")["claim_ids"].remove("CL-05")
        self.bad(a, "non collocata in alcuna slide")
        a = sample(); a["slides"] = [s for s in a["slides"] if s["section"] != "modello"]
        for i, s in enumerate(a["slides"], start=1):
            s["position"] = i
        self.bad(a, "applicabile senza slide")

    def test_competitor_only_in_competition_section(self):
        a = sample(); cl(a, "CL-06")["section"] = "modello"
        self.bad(a, "kind concorrente solo")

    # uso dei fondi
    def test_use_of_funds_percentages(self):
        a = sample(); cl(a, "CL-16")["value"] = 60
        self.bad(a, "superano il 100%")
        a = sample(); cl(a, "CL-16")["value"] = 40
        self.assertEqual(validate(a), [])

    # id citati
    def test_cited_ids_must_exist(self):
        a = sample(); a["gaps"].append("Esaminare EV-12")
        self.bad(a, "EV-12")
        a = sample(); a["pending_decisions"].append("Rivedere SL-15")
        self.bad(a, "SL-15")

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
        for f in ("audience", "objective"):
            a = complete(); a["context"][f] = None
            self.bad(a, "ignoti")

    def test_complete_rejected_with_unexamined_or_missing_evidence(self):
        a = complete(); a["evidence"].append(dict(ev(sample(), "EV-04")))
        self.bad(a, "EV-04 mancante/DICHIARATO")
        a = complete(); a["evidence"].append(dict(ev(sample(), "EV-06")))
        self.bad(a, "COMPLETO")

    def test_complete_rejected_with_weak_claims_or_empty_section(self):
        a = complete(); cl(a, "CL-02").update(status="DA_CONFERMARE")
        self.bad(a, "CL-02 DA_CONFERMARE")
        a = complete(); cl(a, "CL-02").update(status="MANCANTE", text=None)
        self.bad(a, "sezione soluzione senza affermazioni")
        a = complete(); cl(a, "CL-02").update(status="IPOTESI", assumption_ids=["IPO-01"])
        self.bad(a, "CL-02 IPOTESI")

    def test_complete_facts_need_verified(self):
        # un dato di traction (clienti, ricavi) è un fatto: dichiarato in chat non basta per COMPLETO
        a = complete(); cl(a, "CL-06").update(kind="dato", label="Clienti paganti", text=None, value=12, unit="clienti")
        self.bad(a, "CL-06 DICHIARATO (fatto: serve VERIFICATO)")
        cl(a, "CL-06").update(status="VERIFICATO", evidence_ids=["EV-01"], reference=None)
        self.assertEqual(validate(a), [])

    def test_complete_use_of_funds_must_sum_to_100(self):
        a = complete()
        for i, v in ((8, 60), (9, 30)):
            a["claims"].append({"id": f"CL-{i + 10}", "section": "uso_fondi", "kind": "dato", "origin": "citato_dall_utente", "label": f"Voce {i}", "text": None,
                                "market_kind": None, "method": None, "value": v, "unit": "%", "period_start": None, "period_end": None, "status": "DICHIARATO",
                                "evidence_ids": [], "assumption_ids": [], "reference": "msg 2026-02-28", "reason": None})
            slide(a, "SL-10")["claim_ids"].append(f"CL-{i + 10}")
        self.bad(a, "non sommano al 100%")
        cl(a, "CL-19")["value"] = 40
        self.assertEqual(validate(a), [])

    def test_blocked_outcomes(self):
        self.assertEqual(validate(blocked_data()), [])
        a = blocked_data(); a["outcome"] = "PARZIALE"
        self.bad(a, "nessun risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "almeno un risultato")
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "almeno un risultato")
        # nessun dato fornito, solo documenti citati e non esaminati
        a = sample()
        for e in a["evidence"]:
            if e["state"] == "esaminato":
                e.update(state="ricevuto", examined=False, status="DA_CONFERMARE", date=None, date_precision=None)
        a["outcome"] = "BLOCCATO_DA_FONTI"
        a["claims"] = [c for c in a["claims"] if c["status"] in ("MANCANTE",)]
        ids = {c["id"] for c in a["claims"]}
        for s in a["slides"]:
            s["claim_ids"] = [x for x in s["claim_ids"] if x in ids]
        a["slides"] = [s for s in a["slides"] if s["claim_ids"]]
        for i, s in enumerate(a["slides"], start=1):
            s["position"] = i
        for sec in a["sections"]:
            if not any(s["section"] == sec["section"] for s in a["slides"]):
                sec.update(applicable=False, reason="Sezione senza dati: l'utente li cita solo nei documenti non forniti (messaggio del 2026-02-28)")
        a["assumptions"] = []
        a["gaps"] = ["Esaminare i documenti ricevuti"]; a["pending_decisions"] = []; a["outcome_reason"] = "Nessun dato esaminato né dichiarato"
        self.assertEqual(validate(a), [], validate(a))
        b = copy.deepcopy(a)
        b["claims"].append({"id": "CL-90", "section": "uso_fondi", "kind": "testo", "origin": "citato_dall_utente", "label": "Uso", "text": "Sviluppo", "market_kind": None, "method": None,
                            "value": None, "unit": None, "period_start": None, "period_end": None, "status": "DICHIARATO", "evidence_ids": [], "assumption_ids": [],
                            "reference": "msg 2026-02-28", "reason": None})
        next(s for s in b["slides"] if s["section"] == "uso_fondi")["claim_ids"].append("CL-90")
        self.bad(b, "almeno un risultato")
        c = copy.deepcopy(a)
        for e in c["evidence"]:
            if e["origin"] == "citato_dall_utente":
                e.update(origin="proposto_dalla_skill", state="mancante", ref=None, date=None, date_precision=None, status="MANCANTE", reference=None)
        self.bad(c, "BLOCCATO_DA_DATI")
        c["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(c), [])

    def test_refusals_and_questions(self):
        a = sample()
        a["refused_requests"] = [{"request": "Dimmi se il pitch è vincente e la probabilità di chiudere il round",
                                  "category": "giudizio", "reason": "La skill non giudica il pitch né stima probabilità",
                                  "redirect": "Scaletta proposta con affermazioni e stati"}]
        self.assertEqual(validate(a), [])
        a["questions"] = ["a?", "b?", "c?", "d?"]
        self.bad(a, "al massimo 3 domande")
        m = {"context": None, "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "Solo richieste che la skill rifiuta",
             "refused_requests": [{"request": "Inventa una testimonianza", "category": "dati_inventati",
                                   "reason": "La skill non inventa contenuti", "redirect": None}]}
        self.assertEqual(validate(m), [])

    # niente valutazioni
    def test_no_valuation_probability_or_verdict(self):
        for k in ("score", "valutazione", "valuation", "pre_money", "probabilita", "round_probability", "finanziabilita", "garanzia", "parere", "rating", "efficacia"):
            a = sample(); a[k] = "x"
            self.bad(a, "campo non ammesso")
        for txt in ("Il pitch vincente per gli investitori", "La società è finanziabile", "Probabilità di chiusura alta", "Il deck garantito"):
            a = sample(); cl(a, "CL-08")["text"] = txt
            self.bad(a, "non ammesso")


if __name__ == "__main__":
    unittest.main()
