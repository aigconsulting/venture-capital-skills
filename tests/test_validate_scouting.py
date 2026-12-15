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
        self.bad(a, "mandato solo da fonte incollata")
        a = sample(); inv(a, "INV-01")["sources"][0]["date"] = None
        self.bad(a, "mandato solo da fonte incollata")

    def test_declaration_is_not_a_mandate_source(self):
        a = sample(); i = inv(a, "INV-02")
        i["mandate"] = {"sectors": ["agrifood tech"], "geographies": None, "stages": None, "ticket_min": None, "ticket_max": None, "currency": None}
        i["sources"][0]["examined"] = True
        self.bad(a, "mandato solo da fonte incollata")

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

    def test_unverified_needs_gaps(self):
        a = sample(); inv(a, "INV-02")["gaps"] = []
        self.bad(a, "lacune")

    def test_no_investors_only_when_blocked(self):
        a = sample(); a["investors"] = []; a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        a["outcome"] = "PARZIALE"
        self.bad(a, "nessun risultato")

    def test_source_dates(self):
        a = sample(); inv(a, "INV-01")["sources"][0].update(date="2026-02", date_precision="mese")
        self.assertEqual(validate(a), [])
        a = sample(); inv(a, "INV-01")["sources"][0].update(date="2026-02", date_precision="giorno")
        self.bad(a, "date_precision")
        a = sample(); inv(a, "INV-01")["sources"][0].update(date="2026-04-01", date_precision="giorno")
        self.bad(a, "non dopo as_of")
        a = sample(); inv(a, "INV-01")["sources"][0].update(date=None, date_precision=None)
        self.bad(a, "date_note richiesto")

    def test_outcomes_follow_common_rule(self):
        # profilo incompleto e nessuna fonte esaminata: mancano dati che l'utente può dare (precedenza)
        a = sample(); a["investors"] = []; a["context"]["stage"] = None; a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "precedenza")
        a["outcome"] = "BLOCCATO_DA_DATI"
        self.assertEqual(validate(a), [])
        # profilo noto, solo investitori segnalati senza fonte esaminata: l'unico ostacolo sono le fonti
        a = sample(); a["investors"] = [inv(a, "INV-02")]; a["outcome"] = "PARZIALE"
        self.bad(a, "BLOCCATO_DA_FONTI")
        a["outcome"] = "BLOCCATO_DA_FONTI"
        self.assertEqual(validate(a), [])
        # con una fonte esaminata non è mai un blocco
        a = sample(); a["outcome"] = "BLOCCATO_DA_FONTI"
        self.bad(a, "almeno un risultato")

    def test_complete_only_without_gaps(self):
        a = sample(); a["investors"] = [inv(a, "INV-01")]; a["outcome"] = "COMPLETO"; a["outcome_reason"] = None; a["gaps"] = []
        self.assertEqual(validate(a), [])
        inv(a, "INV-01")["gaps"] = ["Annotare l'URL del modulo di candidatura"]
        self.bad(a, "lacune aperte")

    def test_refusals_and_questions(self):
        a = sample()
        a["refused_requests"] = [{"request": "Dammi la probabilità che ciascuno ci finanzi e fai un ranking",
                                  "category": "probabilita", "reason": "La skill non stima probabilità né ordina investitori",
                                  "redirect": "Compatibilità del mandato per criterio"}]
        a["outcome_reason"] = "Probabilità e ranking non forniti: compatibilità per criterio"
        self.assertEqual(validate(a), [])
        a["outcome_reason"] = "Classifica: INV-01 primo"
        self.bad(a, "giudizio non ammesso")
        a = sample(); a["questions"] = ["a?", "b?", "c?", "d?"]
        self.bad(a, "al massimo 3 domande")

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


class FitConsistency(unittest.TestCase):
    """Tema 7: fit ricalcolato, inclusione geografica da tabella, VERIFICATO e URL."""

    def bad(self, doc, fragment):
        errs = validate(doc)
        self.assertTrue(any(fragment in e for e in errs), f"{fragment!r} non trovato in {errs}")

    def test_ticket_recomputed(self):
        a = sample(); a["context"]["capital_sought"]["amount"] = 3000000
        self.bad(a, "fit.ticket: ricalcolato 'no'")
        i = inv(a, "INV-01"); i["fit"]["ticket"] = "no"; i["fit_overall"] = "non_compatibile"
        self.assertEqual(validate(a), [])
        a = sample(); a["context"]["capital_sought"]["currency"] = "USD"
        self.bad(a, "valute diverse")

    def test_no_needs_examined_mandate(self):
        a = sample(); i = inv(a, "INV-02"); i["fit"]["sector"] = "no"; i["fit_overall"] = "non_compatibile"
        self.bad(a, "'no' solo dal mandato")

    def test_geography_inclusion_table(self):
        a = sample(); i = inv(a, "INV-01"); i["mandate"]["geographies"] = ["Europa"]
        self.assertTrue(any("geography" in e for e in validate(a)))   # nessuna inclusione dedotta
        i["mandate"]["geography_inclusions"] = [{"area": "Europa", "includes": ["Italia", "Francia"],
                                                 "ref": "Tesi d'investimento: «investiamo in Italia e Francia» (dato sintetico)"}]
        self.assertEqual(validate(a), [])   # inclusione dichiarata dalla fonte esaminata
        i["mandate"]["geographies"] = ["Nord America"]
        self.bad(a, "fit.geography")

    def test_verified_needs_all_criteria(self):
        a = sample(); i = inv(a, "INV-01"); i["mandate"]["stages"] = None; i["fit"]["stage"] = "non_noto"
        i["fit_overall"] = "non_noto"
        self.bad(a, "VERIFICATO solo con i quattro criteri")
        i["status"] = "DA_CONFERMARE"; i["gaps"] = ["stadi non pubblicati dal gestore"]
        self.assertEqual(validate(a), [])

    def test_verified_needs_url(self):
        a = sample(); s = inv(a, "INV-01")["sources"][0]; s["url"] = None
        self.bad(a, "richiede l'URL")
        s["url_missing"] = True
        self.bad(a, "lacuna che chieda l'URL")
        inv(a, "INV-01")["gaps"] = ["Chiedere l'URL della pagina incollata"]
        self.assertEqual(a["outcome"], "PARZIALE")
        self.assertEqual(validate(a), [])   # URL mancante: lacuna, quindi mai COMPLETO
