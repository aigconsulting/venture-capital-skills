import copy
import json
import pathlib
import unittest

from scripts.dilution import simulate
from scripts.dilution import compute, compute_pct
from scripts.validate_cap_table import validate

EXAMPLE_PCT = pathlib.Path(__file__).resolve().parents[1] / "vc-cap-table-simulator" / "references" / "example-cap-table-solo-percentuali.json"
EXAMPLE = pathlib.Path(__file__).resolve().parents[1] / "vc-cap-table-simulator" / "references" / "example-cap-table.json"


def sample():
    return copy.deepcopy(json.loads(EXAMPLE.read_text(encoding="utf-8")))


def sample_pct():
    return copy.deepcopy(json.loads(EXAMPLE_PCT.read_text(encoding="utf-8")))


def complete(doc):
    """Scheda COMPLETO valida: soci, pool e perimetro VERIFICATO da documenti esaminati e datati (fatti), termini del
    round dichiarati con riferimento al messaggio (scelte), perimetro assente."""
    ver = lambda ids: {"status": "VERIFICATO", "document_ids": ids, "reference": None}
    doc["context"]["as_of"] = "2026-12-10"
    doc["documents"] = [
        {"id": "DOC-01", "ref": "Libro soci aggiornato", "kind": "libro_soci", "date": "2026-11-01", "date_precision": "giorno", "examined": True},
        {"id": "DOC-02", "ref": "Statuto vigente", "kind": "statuto", "date": "2026-10-15", "date_precision": "giorno", "examined": True},
    ]
    doc["shareholders"] = [{"id": "SH-01", "name": "A", "shares": 6000000, "pct": None, **ver(["DOC-01"])},
                           {"id": "SH-02", "name": "B", "shares": 4000000, "pct": None, **ver(["DOC-01"])}]
    doc["option_pool"] = {"shares": 0, "pct": None, **ver(["DOC-01", "DOC-02"])}
    doc["perimeter"] = {k: {"value": "assenti", **ver(["DOC-02"])} for k in ("safe", "convertibili", "preferenze", "secondari", "diritti_speciali")}
    r = compute({"SH-01": 6000000, "SH-02": 4000000}, 0, 4000000, 1000000)
    doc["scenarios"] = [{"id": "SCN-01", "label": "base", "pre_money": 4000000, "investment": 1000000, "pool_target_post_pct": None,
                         "terms": {"status": "DICHIARATO", "document_ids": None, "reference": "Messaggio dell'utente del 2026-12-10"},
                         "status": "IPOTESI", "result": r}]
    doc["outcome"] = "COMPLETO"
    doc["outcome_reason"] = None
    doc["gaps"] = []
    return doc


def scn(doc, sid):
    return next(s for s in doc["scenarios"] if s["id"] == sid)


def sh(doc, hid):
    return next(s for s in doc["shareholders"] if s["id"] == hid)


def blocked(doc):
    doc["outcome"] = "BLOCCATO_DA_DATI"
    doc["outcome_reason"] = "dati mancanti"
    for s in doc["scenarios"]:
        s["result"] = None
        s["status"] = "MANCANTE"
    return doc


class Engine(unittest.TestCase):
    def test_matches_simple_dilution_without_pool(self):
        r = compute({"A": 600, "B": 400}, 0, 4000000, 1000000)
        d = simulate(4000000, 1000000, {"A": .6, "B": .4})
        self.assertAlmostEqual(r["ownership"]["A"], d["existing"]["A"])
        self.assertAlmostEqual(r["new_investor_pct"], d["new_investor"])
        self.assertAlmostEqual(r["post_money"], d["post_money"])

    def test_pool_target_hits_target_and_price_consistent(self):
        r = compute({"A": 5000000, "B": 3000000}, 500000, 9000000, 3000000, 0.10)
        self.assertAlmostEqual(r["pool_post_pct"], 0.10)
        self.assertAlmostEqual(r["new_investor_pct"], 0.25)
        self.assertAlmostEqual(r["price_per_share"] * (r["post_total_shares"] - r["new_investor_shares"]), 9000000)
        self.assertAlmostEqual(sum(r["ownership"].values()) + r["pool_post_pct"] + r["new_investor_pct"], 1)

    def test_invalid_inputs(self):
        for args in [({"A": 1}, 0, 0, 1), ({"A": 1}, 0, 1, True), ({"A": 0}, 0, 1, 1), ({}, 0, 1, 1),
                     ({"A": 1}, -1, 1, 1), ({"A": 1}, 0, 1, 1, 0.8), ({"A": 1}, 0, 1, 1, 1.5), ({"A": 1}, 0, float("nan"), 1)]:
            with self.assertRaises(ValueError):
                compute(*args)

    def test_existing_pool_above_target(self):
        with self.assertRaises(ValueError):
            compute({"A": 100}, 500, 1000, 100, 0.05)


class ValidateCapTable(unittest.TestCase):
    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_example_passes(self):
        self.assertEqual(validate(sample()), [])

    def test_blocked_rejected_when_a_scenario_is_computable(self):
        self.bad(blocked(sample()), "almeno un risultato")

    def test_missing_amounts_no_calculation(self):
        a = sample(); scn(a, "SCN-01")["investment"] = None
        self.bad(a, "non si calcola")
        s = scn(a, "SCN-01"); s["result"] = None
        self.bad(a, "MANCANTE")
        s["status"] = "MANCANTE"
        self.assertEqual(validate(a), [])

    def test_missing_shares_blocks_everything(self):
        a = sample(); h = sh(a, "SH-03"); h["shares"] = None; h["status"] = "MANCANTE"
        self.bad(a, "non si calcola")
        blocked(a)
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")

    def test_zero_and_placeholders_rejected(self):
        a = sample(); sh(a, "SH-03")["shares"] = 0
        self.bad(a, "mai 0")
        a = sample(); scn(a, "SCN-01")["pre_money"] = 0
        self.bad(a, "mai 0")
        a = sample(); a["context"]["company"] = "TBD"
        self.bad(a, "segnaposto")
        a = sample(); a["context"]["currency"] = None
        self.assertEqual(validate(a), [])

    def test_result_is_recomputed(self):
        a = sample(); scn(a, "SCN-01")["result"]["new_investor_pct"] = 0.30
        self.bad(a, "ricalcolato")
        a = sample(); scn(a, "SCN-02")["result"]["ownership"]["SH-01"] = 0.5
        self.bad(a, "ownership.SH-01")
        a = sample(); scn(a, "SCN-02")["result"]["price_per_share"] *= 1.01
        self.bad(a, "price_per_share")

    def test_result_within_tolerance(self):
        a = sample(); scn(a, "SCN-01")["result"]["new_investor_pct"] += 5e-7
        self.assertEqual(validate(a), [])

    def test_shares_must_sum_to_100(self):
        a = sample()
        for h in a["shareholders"]:
            h["pct"] = None
        a["option_pool"]["shares"] = 0
        pcts = {"SH-01": 5 / 9, "SH-02": 3 / 9, "SH-03": 1 / 9}
        for k, v in pcts.items():
            sh(a, k)["pct"] = v
        for s in a["scenarios"][:2]:
            s["result"] = None
        # senza risultati ricalcolati lo scenario deve essere rifiutato: qui si controlla solo la somma
        errs = validate(a)
        self.assertFalse(any("sommare" in e or ".pct" in e for e in errs), errs)
        sh(a, "SH-03")["pct"] = 0.2
        self.bad(a, ".pct")

    def test_result_shares_sum_check(self):
        a = sample(); r = scn(a, "SCN-01")["result"]; r["pool_post_pct"] = 0.5
        self.bad(a, "sommare al 100%")

    def test_verified_needs_examined_dated_document(self):
        a = sample(); a["documents"][0]["examined"] = False
        self.bad(a, "VERIFICATO richiede")
        a = sample(); a["documents"][0]["date"] = None
        self.bad(a, "VERIFICATO richiede")
        a = sample(); a["documents"][0]["kind"] = "dichiarazione"
        self.bad(a, "VERIFICATO richiede")
        a = sample(); sh(a, "SH-01")["document_ids"] = None
        self.bad(a, "VERIFICATO richiede")

    def test_declared_needs_reference(self):
        a = sample(); sh(a, "SH-03")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")

    def test_status_errors_list_allowed_vocabulary(self):
        a = sample(); sh(a, "SH-01")["status"] = "STATO_INESISTENTE"
        errs = validate(a)
        self.assertTrue(any("CONFLITTO_FONTI" in e and "DECISIONE_APPROVATA" in e and "NON_APPLICABILE" in e for e in errs), errs)
        a = sample(); scn(a, "SCN-01")["status"] = "VERIFICATO"
        self.bad(a, "IPOTESI")
        a = sample(); a["outcome"] = "FINITO"
        self.bad(a, "BLOCCATO_DA_FONTI")

    def test_scenarios_cannot_be_decisions(self):
        a = sample(); scn(a, "SCN-01")["status"] = "DECISIONE_APPROVATA"
        self.bad(a, "gli scenari sono ipotesi")

    def test_complete_requires_known_perimeter(self):
        a = complete(sample())
        a["perimeter"]["convertibili"] = {"value": "non_noto", "status": "MANCANTE", "document_ids": None, "reference": None}
        self.bad(a, "perimetro non noto")
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "Perimetro non noto"; a["gaps"] = ["Chiedere se esistono convertibili"]
        self.assertEqual(validate(a), [])

    def test_non_noto_perimeter_needs_unknown_status(self):
        a = sample(); a["perimeter"]["convertibili"]["status"] = "VERIFICATO"
        self.bad(a, "non_noto")

    def test_out_of_model_instruments_not_applicable(self):
        a = sample(); a["perimeter"]["safe"] = {"value": "presenti", "status": "DICHIARATO", "document_ids": None, "reference": "Dichiarazione dell'impresa"}
        self.bad(a, "NON_APPLICABILE")
        for s in a["scenarios"]:
            s["status"] = "NON_APPLICABILE"; s["result"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "COMPLETO"
        self.bad(a, "strumenti fuori modello presenti")

    def test_outcome_reason_and_gaps_required(self):
        a = sample(); a["outcome_reason"] = ""
        self.bad(a, "outcome_reason")
        a = sample(); a["gaps"] = []
        self.bad(a, "gaps")

    def test_blocked_by_sources_and_precedence(self):
        # dati di base presenti: c'è un risultato, nessun blocco
        a = blocked(sample()); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "almeno un risultato")
        # manca un dato che l'utente può dare: precedenza di BLOCCATO_DA_DATI
        a = sample(); h = sh(a, "SH-03"); h["shares"] = None; h["status"] = "MANCANTE"
        blocked(a); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "precedenza")

    def test_forbidden_keys(self):
        for k in ("valutazione_congrua", "offerta_equa", "garanzia", "consulenza_di_investimento", "previsione"):
            a = sample(); scn(a, "SCN-01")[k] = True
            self.bad(a, "campo non ammesso")

    def test_document_dated_after_analysis(self):
        a = sample(); a["documents"][0]["date"] = "2027-01-01"
        self.bad(a, "successiva")

    def test_duplicate_ids_and_formats(self):
        a = sample(); sh(a, "SH-02")["id"] = "SH-01"
        self.bad(a, "duplicato")
        a = sample(); scn(a, "SCN-01")["id"] = "S1"
        self.bad(a, "SCN-nn")

    def test_pool_target_validation(self):
        a = sample(); scn(a, "SCN-02")["pool_target_post_pct"] = 1.5
        self.bad(a, "pool_target_post_pct")
        a = sample(); scn(a, "SCN-02")["pool_target_post_pct"] = 0.01
        self.bad(a, "non calcolabile")


class PercentageOnly(unittest.TestCase):
    bad = ValidateCapTable.bad

    def test_pct_only_example_passes(self):
        self.assertEqual(validate(sample_pct()), [])

    def test_pct_only_declared_is_allowed_and_blocks_calculation(self):
        a = sample_pct()
        a["scenarios"][0]["investment"] = 1500000
        a["scenarios"][0]["result"] = None
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")

    def test_pct_only_cannot_be_missing_status(self):
        a = sample_pct(); sh(a, "SH-01")["status"] = "MANCANTE"
        self.bad(a, "incompatibile con pct valorizzato")

    def test_pct_only_declared_needs_reference_and_verified_needs_document(self):
        a = sample_pct(); sh(a, "SH-01")["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample_pct(); sh(a, "SH-01")["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_pct_sum_90_blocks(self):
        a = sample_pct()
        sh(a, "SH-01")["pct"] = 0.5; sh(a, "SH-02")["pct"] = 0.3; sh(a, "SH-03")["pct"] = 0.1
        self.bad(a, "lacuna sulle quote percentuali")
        a["gaps"].append("Le quote dichiarate sommano al 90%: socio omesso, pool o errore?")
        self.assertEqual(validate(a), [])

    def test_pct_sum_110_blocks(self):
        a = sample_pct()
        sh(a, "SH-01")["pct"] = 0.6; sh(a, "SH-02")["pct"] = 0.3; sh(a, "SH-03")["pct"] = 0.2
        a["gaps"].append("Le quote dichiarate sommano al 110%")
        self.assertEqual(validate(a), [])
        a["scenarios"][0]["status"] = "IPOTESI"
        self.bad(a, "MANCANTE")

    def test_pct_sum_wrong_prevents_calculation_and_complete(self):
        a = sample_pct()
        sh(a, "SH-03")["pct"] = 0.2
        a["gaps"].append("Quote che sommano al 110%")
        a["scenarios"][0]["investment"] = 1500000
        a["scenarios"][0]["result"] = {"post_money": 7500000}
        self.bad(a, "non si calcola")
        a["scenarios"][0]["result"] = None
        a["outcome"] = "COMPLETO"
        self.bad(a, "COMPLETO")
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")

    def test_pct_sum_tolerance_and_pool_pct(self):
        a = sample_pct()
        sh(a, "SH-01")["pct"] = 0.55 + 4e-6
        self.assertEqual(validate(a), [])
        a = sample_pct()
        sh(a, "SH-01")["pct"] = 0.45
        a["option_pool"]["pct"] = 0.1
        a["option_pool"]["status"] = "DICHIARATO"; a["option_pool"]["reference"] = "Messaggio dell'utente del 2026-03-01"
        self.assertEqual(validate(a), [])


class CompleteRule(unittest.TestCase):
    bad = ValidateCapTable.bad

    def test_complete_with_verified_facts_and_declared_terms(self):
        self.assertEqual(validate(complete(sample())), [])

    def test_complete_rejects_declared_facts(self):
        # quote, azioni, pool e perimetro sono fatti: dichiarati in chat non bastano per COMPLETO
        a = complete(sample()); sh(a, "SH-01").update(status="DICHIARATO", document_ids=None, reference="Messaggio dell'utente del 2026-12-10")
        self.bad(a, "SH-01 DICHIARATO (fatto")
        a = complete(sample()); a["option_pool"].update(status="DICHIARATO", document_ids=None, reference="Messaggio dell'utente")
        self.bad(a, "option_pool DICHIARATO")
        a = complete(sample()); a["perimeter"]["safe"].update(status="DICHIARATO", document_ids=None, reference="Messaggio dell'utente")
        self.bad(a, "perimeter.safe DICHIARATO")

    def test_complete_needs_round_terms(self):
        a = complete(sample()); del a["scenarios"][0]["terms"]
        self.bad(a, "terms")
        a = complete(sample()); a["scenarios"][0]["terms"]["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = complete(sample()); a["scenarios"][0]["terms"]["status"] = "VERIFICATO"
        self.bad(a, "VERIFICATO richiede")

    def test_complete_rejects_unconfirmed_statuses(self):
        a = complete(sample()); sh(a, "SH-01")["status"] = "DA_CONFERMARE"
        self.bad(a, "SH-01 DA_CONFERMARE")
        a = complete(sample()); a["option_pool"]["status"] = "DA_CONFERMARE"
        self.bad(a, "option_pool DA_CONFERMARE")

    def test_complete_rejects_unknown_perimeter(self):
        a = complete(sample())
        a["perimeter"]["safe"] = {"value": "non_noto", "status": "MANCANTE", "document_ids": None, "reference": None}
        self.bad(a, "perimetro non noto")

    def test_complete_verified_terms_with_term_sheet(self):
        a = complete(sample())
        a["documents"].append({"id": "DOC-03", "ref": "Term sheet", "kind": "term_sheet", "date": "2026-12-01", "date_precision": "giorno", "examined": True})
        a["scenarios"][0]["terms"] = {"status": "VERIFICATO", "document_ids": ["DOC-03"], "reference": None}
        self.assertEqual(validate(a), [])

    def test_partial_with_declared_data(self):
        a = complete(sample()); sh(a, "SH-01").update(status="DICHIARATO", document_ids=None, reference="Messaggio dell'utente del 2026-12-10")
        a["outcome"] = "PARZIALE"; a["outcome_reason"] = "dati solo dichiarati"; a["gaps"] = ["Verificare SH-01 sul libro soci"]
        self.assertEqual(validate(a), [])
        a = complete(sample()); a["outcome"] = "PARZIALE"; a["outcome_reason"] = "x"; a["gaps"] = ["y"]
        self.bad(a, "COMPLETO")


class DocumentDates(unittest.TestCase):
    """Tema 2: data leggibile anche parziale, con date_precision; senza data date_note; data dopo as_of non verifica."""
    bad = ValidateCapTable.bad

    def test_partial_date_verifies(self):
        a = complete(sample()); a["documents"][0].update(date="2026-11", date_precision="mese")
        self.assertEqual(validate(a), [])

    def test_undated_or_future_document_does_not_verify(self):
        a = complete(sample()); a["documents"][0].update(date=None, date_precision=None)
        self.bad(a, "date_note richiesto")
        a["documents"][0]["date_note"] = "data non indicata nel libro soci incollato"
        self.bad(a, "VERIFICATO richiede")
        a = complete(sample()); a["documents"][0].update(date="2026-12-20", date_precision="giorno")
        self.bad(a, "non successiva ad as_of")

    def test_shareholders_agreement_can_verify(self):
        a = complete(sample()); a["documents"][1]["kind"] = "patti_parasociali"
        self.assertEqual(validate(a), [])


class Refusals(unittest.TestCase):
    bad = ValidateCapTable.bad

    def test_mixed_refusal_with_arithmetic(self):
        a = sample()
        a["refused_requests"] = [{"request": "Dimmi se la valutazione è congrua e se l'offerta è equa o dobbiamo rilanciare",
                                  "category": "congruita", "reason": "La skill non giudica congruità o equità né dà consulenza",
                                  "redirect": "Aritmetica del round come IPOTESI; per un giudizio un consulente finanziario o legale"}]
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "La valutazione è congrua"
        self.bad(a, "giudizio non ammesso")
        a["outcome_reason"] = "Nessun giudizio sulla valutazione congrua o meno: solo aritmetica"
        self.assertEqual(validate(a), [])

    def test_refusal_only_sheet(self):
        m = {"context": None, "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "Previsione del valore all'exit: la skill non la fa",
             "refused_requests": [{"request": "Quanto varrà la mia quota all'exit?", "category": "previsione",
                                   "reason": "Nessuna previsione di valore", "redirect": "Diluizione del round come IPOTESI"}],
             "questions": ["Vuoi la diluizione del round? Servono azioni dei soci e pool esistente"]}
        self.assertEqual(validate(m), [])
        m["questions"] = ["a?", "b?", "c?", "d?"]
        self.bad(m, "al massimo 3 domande")


class PoolSemantics(unittest.TestCase):
    bad = ValidateCapTable.bad

    def test_pool_zero_declared_vs_unknown(self):
        a = sample(); a["option_pool"] = {"shares": 0, "status": "DICHIARATO", "document_ids": None, "reference": "Messaggio dell'utente: nessun pool"}
        self.assertFalse(any("option_pool" in e for e in validate(a)))  # i risultati andrebbero ricalcolati, il pool no
        a["option_pool"]["reference"] = None
        self.bad(a, "DICHIARATO richiede un riferimento")
        a = sample(); a["option_pool"] = {"shares": 0, "status": "MANCANTE", "document_ids": None, "reference": None}
        self.bad(a, "incompatibile con un valore presente")
        a = sample(); a["option_pool"] = {"shares": None, "status": "DICHIARATO", "document_ids": None, "reference": "x"}
        self.bad(a, "null ammesso solo")

    def test_unknown_pool_blocks_calculation(self):
        a = sample(); a["option_pool"] = {"shares": None, "status": "MANCANTE", "document_ids": None, "reference": None}
        self.bad(a, "non si calcola")

    def test_pool_target_is_a_fraction_not_a_percentage(self):
        a = sample(); scn(a, "SCN-02")["pool_target_post_pct"] = 10
        self.bad(a, "0.1 = 10%")
        a = sample(); scn(a, "SCN-02")["pool_target_post_pct"] = 0
        self.bad(a, "pool_target_post_pct")

    def test_pool_target_counts_existing_pool(self):
        r = compute({"A": 5000000, "B": 3000000}, 500000, 9000000, 3000000, 0.10)
        self.assertAlmostEqual(r["pool_post_pct"], 0.10, places=6)
        self.assertIsInstance(r["new_pool_shares"], int)
        self.assertLessEqual(abs(r["new_pool_shares"] - (0.10 * r["post_total_shares"] - 500000)), 1)


DECL = {"status": "DICHIARATO", "document_ids": None, "reference": "Messaggio dell'utente del 2026-12-10"}


def pct_calc(doc, pool="zero", target=None):
    """Quote solo percentuali con pool noto, pre-money e investimento: calcolo delle sole quote post-round."""
    doc["option_pool"] = {"shares": 0, "pct": None, **DECL} if pool == "zero" else {"shares": None, "pct": 0.1, **DECL}
    if pool != "zero":
        for h, p in zip(doc["shareholders"], (0.5, 0.3, 0.1)):
            h["pct"] = p
    s = doc["scenarios"][0]
    s.update(pre_money=5000000, investment=1500000, pool_target_post_pct=target, status="IPOTESI",
             terms={**DECL})
    pcts = {h["id"]: h["pct"] for h in doc["shareholders"]}
    s["result"] = compute_pct(pcts, 0.0 if pool == "zero" else 0.1, 5000000, 1500000, target)
    doc["outcome"] = "PARZIALE"
    doc["outcome_reason"] = "quote solo percentuali: nessun prezzo per azione né numero di azioni; perimetro non noto"
    return doc


class OutOfModelOutcome(unittest.TestCase):
    bad = ValidateCapTable.bad

    def na(self, doc):
        doc["perimeter"]["safe"] = {"value": "presenti", **DECL}
        for s in doc["scenarios"]:
            s["status"] = "NON_APPLICABILE"; s["result"] = None
        doc["outcome"] = "PARZIALE"; doc["outcome_reason"] = "SAFE presente: fuori modello, nessun calcolo"
        return doc

    def test_partial_with_not_applicable_and_no_calculation(self):
        self.assertEqual(validate(self.na(sample())), [])
        a = self.na(sample()); a["outcome_reason"] = ""
        self.bad(a, "outcome_reason")

    def test_blocked_by_data_rejected_when_base_data_present(self):
        a = self.na(sample()); a["outcome"] = "BLOCCATO_DA_DATI"
        self.bad(a, "almeno un risultato")

    def test_blocked_by_data_with_not_applicable_when_base_data_missing(self):
        a = self.na(sample())
        a["shareholders"] = []
        a["option_pool"] = {"shares": None, "pct": None, "status": "MANCANTE", "document_ids": None, "reference": None}
        for s in a["scenarios"]:
            s["pre_money"] = None; s["investment"] = None
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_DATI")

    def test_not_applicable_still_needs_null_result_and_not_complete(self):
        a = self.na(sample()); a["scenarios"][0]["status"] = "IPOTESI"
        self.bad(a, "NON_APPLICABILE")
        a = self.na(sample()); a["outcome"] = "COMPLETO"
        self.bad(a, "strumenti fuori modello")


class PercentageCalculation(unittest.TestCase):
    bad = ValidateCapTable.bad

    def test_engine_pct_matches_share_engine(self):
        e = compute({"A": 7000000, "B": 3000000}, 0, 3000000, 600000)
        p = compute_pct({"A": .7, "B": .3}, 0.0, 3000000, 600000)
        for k in ("A", "B"):
            self.assertAlmostEqual(e["ownership"][k], p["ownership"][k], places=6)
        self.assertAlmostEqual(p["new_investor_pct"], 1 / 6)
        e = compute({"A": 5000000, "B": 3000000, "C": 1000000}, 1000000, 5000000, 1500000, 0.12)
        p = compute_pct({"A": .5, "B": .3, "C": .1}, 0.1, 5000000, 1500000, 0.12)
        for k in ("A", "B", "C"):
            self.assertAlmostEqual(e["ownership"][k], p["ownership"][k], places=6)
        self.assertAlmostEqual(e["pool_post_pct"], p["pool_post_pct"], places=6)
        self.assertIsNone(p["price_per_share"]); self.assertIsNone(p["post_total_shares"])

    def test_engine_pct_invalid(self):
        for args in [({"A": .5}, 0.0, 1, 1), ({"A": 1.0}, -0.1, 1, 1), ({"A": 1.0}, 0.0, 0, 1),
                     ({"A": .9}, 0.1, 1, 1, 0.8), ({"A": .6}, 0.4, 1000, 100, 0.01)]:
            with self.assertRaises(ValueError):
                compute_pct(*args)

    def test_pct_calculation_allowed_with_declared_zero_pool(self):
        a = pct_calc(sample_pct())
        self.assertEqual(validate(a), [])
        self.assertAlmostEqual(a["scenarios"][0]["result"]["ownership"]["SH-01"], 0.55 * (1 - 1500000 / 6500000))

    def test_pct_calculation_with_pool_pct_and_target(self):
        self.assertEqual(validate(pct_calc(sample_pct(), pool="pct")), [])
        self.assertEqual(validate(pct_calc(sample_pct(), target=0.1)), [])
        self.assertEqual(validate(pct_calc(sample_pct(), pool="pct", target=0.15)), [])

    def test_pct_calculation_tolerance_and_wrong_result(self):
        a = pct_calc(sample_pct()); a["scenarios"][0]["result"]["ownership"]["SH-01"] += 1e-8
        self.assertEqual(validate(a), [])
        a["scenarios"][0]["result"]["ownership"]["SH-01"] += 0.01
        self.bad(a, "ownership.SH-01")

    def test_pct_calculation_cannot_invent_price_or_shares(self):
        for k, v in (("price_per_share", 1.5), ("post_total_shares", 1000000), ("new_investor_shares", 5), ("new_pool_shares", 0)):
            a = pct_calc(sample_pct()); a["scenarios"][0]["result"][k] = v
            self.bad(a, "senza numero di azioni va null")

    def test_pct_calculation_cannot_be_complete_or_blocked(self):
        a = pct_calc(sample_pct()); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None
        self.bad(a, "solo percentuali")
        a = pct_calc(sample_pct()); a["outcome"] = "BLOCCATO_DA_DATI"; a["scenarios"][0]["result"] = None; a["scenarios"][0]["status"] = "MANCANTE"
        self.bad(a, "almeno un risultato")

    def test_pct_calculation_still_blocked_without_known_pool(self):
        a = pct_calc(sample_pct())
        a["option_pool"] = {"shares": None, "pct": None, "status": "MANCANTE", "document_ids": None, "reference": None}
        self.bad(a, "non si calcola")
        a["scenarios"][0]["result"] = None; a["scenarios"][0]["status"] = "MANCANTE"; a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])

    def test_pct_calculation_still_blocked_without_round_amounts(self):
        for f in ("pre_money", "investment"):
            a = pct_calc(sample_pct()); a["scenarios"][0][f] = None
            self.bad(a, "non si calcola")

    def test_pct_calculation_still_blocked_when_quotes_do_not_sum(self):
        a = pct_calc(sample_pct()); sh(a, "SH-03")["pct"] = 0.2
        self.bad(a, "non si calcola")
        self.bad(a, "somm")

    def test_pct_zero_pool_keeps_pct_null(self):
        a = pct_calc(sample_pct()); a["option_pool"]["pct"] = 0.1
        self.bad(a, "pct resta null")

    def test_pct_calculation_pool_above_target_not_computable(self):
        a = pct_calc(sample_pct(), pool="pct", target=0.15)
        a["scenarios"][0]["pool_target_post_pct"] = 0.01
        self.bad(a, "non calcolabile")


class CompleteVerified(unittest.TestCase):
    """COMPLETO con documenti esaminati e datati (statuto, libro soci, visura, term sheet)."""
    bad = ValidateCapTable.bad

    def doc(self):
        a = complete(sample())
        a["documents"].append({"id": "DOC-03", "ref": "Term sheet firmato", "kind": "term_sheet", "date": "2026-12-01", "date_precision": "giorno", "examined": True})
        a["scenarios"][0]["terms"] = {"status": "VERIFICATO", "document_ids": ["DOC-03"], "reference": None}
        return a

    def test_complete_with_examined_dated_documents(self):
        a = self.doc()
        self.assertEqual(a["outcome"], "COMPLETO")
        self.assertEqual(validate(a), [])
        self.assertEqual(a["scenarios"][0]["status"], "IPOTESI")

    def test_complete_rejects_document_not_examined_or_undated(self):
        a = self.doc(); a["documents"][0]["examined"] = False
        self.bad(a, "VERIFICATO richiede")
        a = self.doc(); a["documents"][0]["date"] = None
        self.bad(a, "VERIFICATO richiede")
        a = self.doc(); a["documents"][2]["examined"] = False
        self.bad(a, "VERIFICATO richiede")


if __name__ == "__main__":
    unittest.main()


def investor_only_doc():
    """Pre-money e importo noti, cap table non fornita: scenario solo_quota_investitore (PARZIALE)."""
    doc = blocked(sample_pct())
    doc["shareholders"] = []
    doc["option_pool"] = {"shares": None, "pct": None, "status": "MANCANTE", "document_ids": None, "reference": None}
    doc["scenarios"] = [{"id": "SCN-01", "kind": "solo_quota_investitore", "label": "solo quota del nuovo investitore",
                         "pre_money": 4000000, "investment": 1000000, "pool_target_post_pct": None,
                         "terms": {"status": "DICHIARATO", "document_ids": None, "reference": "Messaggio dell'utente del 2026-12-10"},
                         "status": "IPOTESI",
                         "result": {"post_money": 5000000, "price_per_share": None, "new_investor_shares": None,
                                    "new_pool_shares": None, "post_total_shares": None, "new_investor_pct": 0.2,
                                    "pool_post_pct": None, "ownership": None, "rounding": None}}]
    doc["outcome"] = "PARZIALE"
    doc["outcome_reason"] = "cap table non fornita: solo la quota del nuovo investitore"
    doc["gaps"] = ["cap table non fornita"]
    return doc


class EngineAndFigures(unittest.TestCase):
    """Tema 3: motore unico, azioni intere con residuo, solo quota investitore, nessuna cifra fuori da result."""

    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_validator_uses_dilution_engine(self):
        import scripts.validate_cap_table as v
        import scripts.dilution as d
        self.assertEqual(v.compute.__code__.co_filename, d.compute.__code__.co_filename)
        self.assertFalse(hasattr(v, "TOL_PRICE") and "def compute" in pathlib.Path(v.__file__).read_text(encoding="utf-8"))

    def test_fractional_shares_rejected(self):
        a = sample(); scn(a, "SCN-01")["result"]["new_investor_shares"] = 3166666.67
        self.bad(a, "SCN-01.result.new_investor_shares")

    def test_rounding_required(self):
        a = sample(); scn(a, "SCN-01")["result"]["rounding"] = None
        self.bad(a, "SCN-01.result.rounding")
        a = sample(); scn(a, "SCN-01")["result"]["rounding"]["residual_amount"] = 5
        self.bad(a, "SCN-01.result.rounding")

    def test_investor_only_admitted(self):
        self.assertEqual(validate(investor_only_doc()), [])

    def test_investor_only_wrong_or_complete(self):
        a = investor_only_doc(); a["scenarios"][0]["result"]["new_investor_pct"] = 0.25
        self.bad(a, "new_investor_pct")
        a = investor_only_doc(); a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["gaps"] = []
        self.bad(a, "COMPLETO incompatibile")

    def test_investor_only_not_with_shareholders(self):
        a = sample(); scn(a, "SCN-01")["kind"] = "solo_quota_investitore"
        self.bad(a, "solo senza soci")
        a = investor_only_doc(); a["scenarios"][0]["kind"] = "altro"
        self.bad(a, "SCN-01.kind")

    def test_free_text_figure_rejected(self):
        a = sample(); a["gaps"] = list(a.get("gaps") or []) + ["dopo il round il fondatore A scende al 39,5%"]
        self.bad(a, "testi liberi")

    def test_free_text_input_figures_admitted(self):
        a = sample(); a["gaps"] = list(a.get("gaps") or []) + ["pool obiettivo 10% da confermare"]
        self.assertEqual(validate(a), [])
        a = sample_pct(); a["gaps"] = list(a.get("gaps") or []) + ["quota del socio A 55% da documento"]
        self.assertEqual(validate(a), [])


class VerdictWords(unittest.TestCase):
    def test_proper_name_is_not_a_verdict(self):
        a = sample(); scn(a, "SCN-01")["label"] = "Offerta Altopiano Partners (fittizio), solo aritmetica"
        self.assertEqual(validate(a), [])
        a = sample(); scn(a, "SCN-01")["label"] = "Offerta alta per il mercato"
        self.assertTrue(any("giudizio" in e for e in validate(a)))
