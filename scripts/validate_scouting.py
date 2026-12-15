#!/usr/bin/env python3
"""Valida una scheda di scouting investitori.

Controlla forma e coerenza, non la qualità dell'investitore né l'esito di un round.
Regole: ogni investitore ha almeno una fonte; mandato e criteri `si` solo da fonte esaminata e datata;
la sintesi di compatibilità discende dai quattro criteri; nessun punteggio, ranking, probabilità,
disponibilità di capitale né contatto personale; campi non forniti null.
"""
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vc_common as C  # noqa: E402

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
TYPES = {"fondo_vc", "business_angel", "fondo_di_fondi", "intermediario", "altro", "non_noto"}
SOURCE_KINDS = {"sito", "portafoglio", "comunicato", "stampa", "registro", "dichiarazione"}
CRITERIA = ("sector", "geography", "stage", "ticket")
MATCH = {"si", "no", "non_noto"}
OVERALL = {"compatibile", "non_compatibile", "non_noto"}
FORBIDDEN_KEYS = {
    "score", "punteggio", "rating", "ranking", "probabilita", "probability", "garanzia",
    "disponibilita", "disponibilita_capitale", "available_capital", "email", "telefono", "phone",
    "contatto", "contact", "outreach", "valutazione", "valuation",
}
VERDICT_RE = re.compile(r"\bprobabilit[àa]\s+(di|che)\b|\branking\b|\bclassifica\b|\bpunteggi\w*|\bscore\b"
                        r"|\b(vi|ti|la|le)\s+finanzier\w*|\binvestir[àa]\s+(in|nella|nel)\b", re.IGNORECASE)
ID_RE = re.compile(r"^INV-\d{2,}$")
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
MANDATE_FOR = {"sector": "sectors", "geography": "geographies", "stage": "stages"}
# tabella di inclusione geografica dichiarata nello SKILL (unica deduzione ammessa): area -> paesi inclusi
EU_COUNTRIES = {"austria", "belgio", "bulgaria", "cipro", "croazia", "danimarca", "estonia", "finlandia", "francia",
                "germania", "grecia", "irlanda", "italia", "lettonia", "lituania", "lussemburgo", "malta", "paesi bassi",
                "polonia", "portogallo", "repubblica ceca", "romania", "slovacchia", "slovenia", "spagna", "svezia",
                "ungheria"}
GEO_INCLUDES = {"europa": EU_COUNTRIES, "unione europea": EU_COUNTRIES, "ue": EU_COUNTRIES}


def _norm(v):
    return re.sub(r"\s+", " ", v.strip().lower()) if isinstance(v, str) else None


def geography_covered(geo, mandate_geos):
    """La geografia dell'impresa è nel mandato: stessa voce, oppure paese incluso in un'area della tabella."""
    g = _norm(geo)
    if not g or not isinstance(mandate_geos, list):
        return False
    for m in map(_norm, mandate_geos):
        if m == g or g in GEO_INCLUDES.get(m, ()):
            return True
    return False


def expected_ticket(mandate, cap):
    """fit.ticket ricalcolato: si/no dal ticket del mandato e dal capitale richiesto nella stessa valuta, altrimenti None."""
    if not isinstance(mandate, dict) or not isinstance(cap, dict) or not _num(cap.get("amount")):
        return None
    tmin, tmax = mandate.get("ticket_min"), mandate.get("ticket_max")
    if (tmin is None and tmax is None) or mandate.get("ticket_conflicts"):
        return None
    if _norm(mandate.get("currency")) != _norm(cap.get("currency")):
        return "valuta"
    amt = cap["amount"]
    return "si" if (tmin is None or amt >= tmin) and (tmax is None or amt <= tmax) else "no"


def _iso(v):
    if not isinstance(v, str) or not PARTIAL_DATE.match(v):
        return False
    try:
        date.fromisoformat(v if len(v) == 10 else v + ("-01" if len(v) == 7 else "-01-01"))
        return True
    except ValueError:
        return False


def _full_date(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != ""


def _text_or_null(v):
    return v is None or _text(v)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and v not in (float("inf"), float("-inf"))


def _text_list_or_null(v):
    return v is None or (isinstance(v, list) and v and all(_text(x) for x in v))


def validate(doc):
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    if C.is_refusal_only(doc):
        return C.validate_refusal_only(doc)
    errors = []
    C.scan(doc, errors, FORBIDDEN_KEYS, VERDICT_RE,
           "nessun punteggio, ranking, probabilità, disponibilità di capitale o contatto personale")
    C.check_refused(doc, errors)
    C.check_questions(doc, errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    C.check_context_text(ctx, ("company", "sector", "geography", "stage"), errors)
    # settore mai dedotto (per esempio dal nome della società): citazione delle parole dell'utente (tema 8)
    C.check_context_refs(ctx, ("sector",), errors)
    cap = ctx.get("capital_sought")
    if cap is not None:
        if not isinstance(cap, dict) or not _num(cap.get("amount")) or cap.get("amount") <= 0 or not _text(cap.get("currency")):
            errors.append("context.capital_sought: importo positivo e valuta, oppure null se non fornito")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of = C.as_of_date(ctx)
    # obiettivi e strumento del round: scelte dell'impresa con le parole dell'utente, oppure null
    if not _text_list_or_null(ctx.get("objectives")):
        errors.append("context.objectives: elenco di testi (obiettivi del round come detti dall'utente) oppure null")
    if not _text_or_null(ctx.get("instrument")):
        errors.append("context.instrument: testo (strumento del round come detto dall'utente, per esempio equity) oppure null")

    outcome = doc.get("outcome")
    profile_missing = [f for f in ("sector", "geography", "stage", "capital_sought") if ctx.get(f) is None]
    gaps = [f"profilo incompleto ({', '.join(profile_missing)})"] if profile_missing else []
    has_result = False

    inv = doc.get("investors")
    if inv is None:
        inv = []
    if not isinstance(inv, list):
        errors.append("investors: elenco (vuoto se nessuna fonte esaminata: nessun investitore a memoria)")
        inv = []

    seen = set()
    for n, v in enumerate(inv):
        iid = v.get("id") if isinstance(v, dict) else None
        tag = iid if isinstance(iid, str) else f"investors[{n}]"
        if not isinstance(v, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(iid, str) or not ID_RE.match(iid):
            errors.append(f"{tag}: id nel formato INV-nn")
        elif iid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(iid)
        if not _text(v.get("name")):
            errors.append(f"{tag}.name: richiesto")
        if v.get("type") not in TYPES:
            errors.append(f"{tag}.type: uno tra {sorted(TYPES)}")
        elif v["type"] != "non_noto" and not C.quoted(v.get("type_ref")):
            errors.append(f"{tag}.type_ref: citazione «…» della fonte o dell'utente che dice che tipo di soggetto è; "
                          "senza, type non_noto (mai dedotto dal nome o da una pagina del team)")
        status = v.get("status")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")

        sources = v.get("sources")
        examined = []
        if not isinstance(sources, list) or not sources:
            errors.append(f"{tag}.sources: almeno una fonte richiesta (nessun investitore senza fonte)")
            sources = []
        for s in sources:
            if not isinstance(s, dict) or not _text(s.get("ref")) or s.get("kind") not in SOURCE_KINDS:
                errors.append(f"{tag}.sources: ogni voce richiede ref e kind tra {sorted(SOURCE_KINDS)}")
                continue
            first, dated = C.check_date(s, f"{tag}.sources", errors)
            has_note = C.check_date_note(s, f"{tag}.sources", errors)
            if not isinstance(s.get("examined"), bool):
                errors.append(f"{tag}.sources: examined deve essere true o false")
            elif s["examined"] and s.get("kind") == "dichiarazione":
                errors.append(f"{tag}.sources: una dichiarazione dell'utente non è una fonte esaminata (examined false)")
            elif s["examined"] and not dated and not has_note:
                errors.append(f"{tag}.sources: fonte esaminata senza data: date_note richiesto (non verifica il mandato)")
            url = s.get("url")
            if url is not None and (not _text(url) or not url.startswith(("http://", "https://")) or "@" in url):
                errors.append(f"{tag}.sources: url pubblico http(s) della fonte oppure null")
            if s.get("examined") is True and s.get("kind") != "dichiarazione" and dated and not (as_of and first > as_of):
                examined.append(s)

        mandate = v.get("mandate")
        mandate_known = False
        if mandate is not None:
            if not isinstance(mandate, dict):
                errors.append(f"{tag}.mandate: oggetto oppure null")
            else:
                for f in ("sectors", "geographies", "stages"):
                    if not _text_list_or_null(mandate.get(f)):
                        errors.append(f"{tag}.mandate.{f}: elenco di testi oppure null se non noto")
                tmin, tmax = mandate.get("ticket_min"), mandate.get("ticket_max")
                for f, val in (("ticket_min", tmin), ("ticket_max", tmax)):
                    if val is not None and (not _num(val) or val < 0):
                        errors.append(f"{tag}.mandate.{f}: numero non negativo oppure null")
                if _num(tmin) and _num(tmax) and tmin > tmax:
                    errors.append(f"{tag}.mandate: ticket_min maggiore di ticket_max")
                if (tmin is not None or tmax is not None) and not _text(mandate.get("currency")):
                    errors.append(f"{tag}.mandate.currency: richiesta con un ticket")
                di = mandate.get("direct_investment")
                if di is not None and not isinstance(di, bool):
                    errors.append(f"{tag}.mandate.direct_investment: true (investe direttamente nelle società), false (solo in fondi o tramite terzi) oppure null se la fonte non lo dice")
                    di = None
                conflicts = mandate.get("ticket_conflicts")
                if conflicts is not None:
                    ok = isinstance(conflicts, list) and len(conflicts) >= 2 and all(
                        isinstance(x, dict) and _text(x.get("value_text")) and _text(x.get("source_ref"))
                        and (x.get("date") is None or _iso(x.get("date"))) for x in conflicts)
                    if not ok:
                        errors.append(f"{tag}.mandate.ticket_conflicts: null oppure almeno due voci {{value_text, source_ref, date}} "
                                      "(valori del ticket in conflitto tra fonti, come scritti)")
                    elif tmin is not None or tmax is not None:
                        errors.append(f"{tag}.mandate: con ticket in conflitto tra fonti ticket_min e ticket_max null (non si sceglie una versione)")
                mandate_known = any(mandate.get(f) is not None for f in
                                    ("sectors", "geographies", "stages", "ticket_min", "ticket_max", "direct_investment"))
                if mandate_known and not examined:
                    errors.append(f"{tag}.mandate: mandato solo da fonte incollata, esaminata e datata non dopo as_of (non da dichiarazione)")

        fit = v.get("fit")
        if not isinstance(fit, dict) or any(fit.get(c) not in MATCH for c in CRITERIA):
            fit = None
            errors.append(f"{tag}.fit: criteri {list(CRITERIA)} ciascuno con valore tra {sorted(MATCH)}")
        else:
            for c in CRITERIA:
                if fit[c] == "si":
                    if not examined:
                        errors.append(f"{tag}.fit.{c}: 'si' solo con fonte esaminata e datata")
                    if isinstance(mandate, dict):
                        known = (mandate.get("ticket_min") is not None or mandate.get("ticket_max") is not None) if c == "ticket" \
                            else mandate.get(MANDATE_FOR[c]) is not None
                        if not known:
                            errors.append(f"{tag}.fit.{c}: 'si' ma mandato corrispondente non noto")
                    else:
                        errors.append(f"{tag}.fit.{c}: 'si' senza mandato")
            md = mandate if isinstance(mandate, dict) else {}
            if md.get("ticket_conflicts") and fit["ticket"] != "non_noto":
                errors.append(f"{tag}.fit.ticket: non_noto con ticket in conflitto tra fonti")
            for c in CRITERIA:
                if fit[c] == "no" and (not examined or not isinstance(mandate, dict)):
                    errors.append(f"{tag}.fit.{c}: 'no' solo dal mandato di una fonte esaminata e datata (altrimenti non_noto)")
            et = expected_ticket(mandate, cap) if examined else None
            if et == "valuta" and fit["ticket"] != "non_noto":
                errors.append(f"{tag}.fit.ticket: non_noto con ticket e capitale richiesto in valute diverse (nessuna conversione)")
            elif et in ("si", "no") and fit["ticket"] != et:
                errors.append(f"{tag}.fit.ticket: ricalcolato {et!r} da ticket_min/ticket_max e capitale richiesto, trovato {fit['ticket']!r}")
            if fit["geography"] == "si" and isinstance(mandate, dict) and mandate.get("geographies") is not None \
                    and not geography_covered(ctx.get("geography"), mandate.get("geographies")):
                errors.append(f"{tag}.fit.geography: 'si' solo se la geografia dell'impresa è nel mandato o inclusa in un'area "
                              "della tabella dello SKILL (Europa e Unione europea includono i paesi UE)")
            vals = [fit[c] for c in CRITERIA]
            expected = "compatibile" if all(x == "si" for x in vals) else "non_compatibile" if "no" in vals else "non_noto"
            if md.get("direct_investment") is False:
                expected = "non_compatibile"   # investe solo in fondi o tramite terzi: non nelle società
            if v.get("fit_overall") != expected:
                errors.append(f"{tag}.fit_overall: deve discendere dai criteri (atteso {expected!r})")
        if v.get("fit_overall") not in OVERALL:
            errors.append(f"{tag}.fit_overall: uno tra {sorted(OVERALL)}")

        ch = v.get("application_channel")
        if ch is not None:
            if not isinstance(ch, dict) or not _text(ch.get("url")) or not ch["url"].startswith(("http://", "https://")):
                errors.append(f"{tag}.application_channel: oggetto con url pubblico oppure null (nessun contatto personale)")
            elif "@" in ch["url"]:
                errors.append(f"{tag}.application_channel: indirizzi email non ammessi")

        if status == "VERIFICATO" and not examined:
            errors.append(f"{tag}: VERIFICATO richiede una fonte esaminata e datata")
        if status == "VERIFICATO" and isinstance(fit, dict) and any(fit[c] == "non_noto" for c in CRITERIA):
            errors.append(f"{tag}: VERIFICATO solo con i quattro criteri determinati dalla fonte (con un criterio non_noto: DA_CONFERMARE)")
        has_url = any(_text(s.get("url")) or (_text(s.get("ref")) and s["ref"].startswith(("http://", "https://"))) for s in examined)
        url_missing = any(s.get("url_missing") is True for s in examined)
        for s in sources:
            if isinstance(s, dict) and s.get("url_missing") not in (None, True, False):
                errors.append(f"{tag}.sources: url_missing true, false oppure assente")
        if status == "VERIFICATO" and examined and not has_url:
            if not url_missing:
                errors.append(f"{tag}: VERIFICATO richiede l'URL della fonte esaminata (url), oppure url_missing true con una lacuna")
            elif not any(isinstance(g, str) and "url" in g.lower() for g in (v.get("gaps") or [])):
                errors.append(f"{tag}.gaps: con url_missing true una lacuna che chieda l'URL della fonte")
        inv_gaps = v.get("gaps")
        if not isinstance(inv_gaps, list) or not all(_text(g) for g in inv_gaps):
            errors.append(f"{tag}.gaps: elenco di lacune (testo), vuoto solo per un investitore senza lacune")
            inv_gaps = []
        if status != "VERIFICATO" and not inv_gaps:
            errors.append(f"{tag}.gaps: lacune e verifiche richieste per un investitore non verificato")
        if examined:
            has_result = True
        if status != "VERIFICATO":
            gaps.append(f"{tag} {status}")
        if isinstance(fit, dict) and any(fit.get(c) == "non_noto" for c in CRITERIA):
            gaps.append(f"{tag}: criteri non_noto")
        if inv_gaps:
            gaps.append(f"{tag}: lacune aperte")
        if isinstance(mandate, dict) and mandate.get("ticket_conflicts"):
            gaps.append(f"{tag}: ticket in conflitto tra fonti")

    if isinstance(doc.get("pending_decisions"), list) or doc.get("pending_decisions") is not None:
        C.check_pending(doc, errors)
    C.check_outcome(doc, errors, has_result, bool(profile_missing), True, gaps)
    return errors


main = C.main_for(validate, "validate_scouting.py <scheda.json>")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
