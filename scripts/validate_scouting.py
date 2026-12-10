#!/usr/bin/env python3
"""Valida una scheda di scouting investitori.

Controlla forma e coerenza, non la qualità dell'investitore né l'esito di un round.
Regole: ogni investitore ha almeno una fonte; mandato e criteri `si` solo da fonte esaminata e datata;
la sintesi di compatibilità discende dai quattro criteri; nessun punteggio, ranking, probabilità,
disponibilità di capitale né contatto personale; campi non forniti null.
"""
import json
import re
import sys
from datetime import date

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
TYPES = {"fondo_vc", "business_angel", "fondo_di_fondi", "intermediario", "altro"}
SOURCE_KINDS = {"sito", "portafoglio", "comunicato", "registro", "dichiarazione"}
CRITERIA = ("sector", "geography", "stage", "ticket")
MATCH = {"si", "no", "non_noto"}
OVERALL = {"compatibile", "non_compatibile", "non_noto"}
FORBIDDEN_KEYS = {
    "score", "punteggio", "rating", "ranking", "probabilita", "probability", "garanzia",
    "disponibilita", "disponibilita_capitale", "available_capital", "email", "telefono", "phone",
    "contatto", "contact", "outreach", "valutazione", "valuation",
}
ID_RE = re.compile(r"^INV-\d{2,}$")
PARTIAL_DATE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
MANDATE_FOR = {"sector": "sectors", "geography": "geographies", "stage": "stages"}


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


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun punteggio, probabilità, disponibilità di capitale o contatto personale)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, float) and not _num(node):
        errors.append(f"{path}: numero non finito")


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("company", "sector", "geography", "stage"):
        if not _text_or_null(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    cap = ctx.get("capital_sought")
    if cap is not None:
        if not isinstance(cap, dict) or not _num(cap.get("amount")) or cap.get("amount") <= 0 or not _text(cap.get("currency")):
            errors.append("context.capital_sought: importo positivo e valuta, oppure null se non fornito")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    elif outcome == "COMPLETO" and any(ctx.get(f) is None for f in ("sector", "geography", "stage", "capital_sought")):
        errors.append("outcome COMPLETO incompatibile con profilo incompleto (settore, geografia, stadio, capitale)")

    inv = doc.get("investors")
    if inv in (None, []) and outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
        return errors  # nessun investitore da schedare senza fonti: non se ne inventa uno
    if not isinstance(inv, list) or not inv:
        errors.append("investors: elenco non vuoto richiesto (vuoto o null solo con esito bloccato)")
        return errors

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
        status = v.get("status")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune (ammessi {sorted(STATUSES)}; PARZIALE e COMPLETO sono esiti della scheda, non stati)")

        sources = v.get("sources")
        examined = []
        if not isinstance(sources, list) or not sources:
            errors.append(f"{tag}.sources: almeno una fonte richiesta (nessun investitore senza fonte)")
            sources = []
        for s in sources:
            if not isinstance(s, dict) or not _text(s.get("ref")) or s.get("kind") not in SOURCE_KINDS:
                errors.append(f"{tag}.sources: ogni voce richiede ref e kind tra {sorted(SOURCE_KINDS)}")
                continue
            if s.get("date") is not None and not _iso(s.get("date")):
                errors.append(f"{tag}.sources: data AAAA, AAAA-MM o AAAA-MM-GG oppure null")
            if not isinstance(s.get("examined"), bool):
                errors.append(f"{tag}.sources: examined deve essere true o false")
            if s.get("examined") is True and s.get("kind") != "dichiarazione" and s.get("date") is not None:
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
                mandate_known = any(mandate.get(f) is not None for f in
                                    ("sectors", "geographies", "stages", "ticket_min", "ticket_max"))
                if mandate_known and not examined:
                    errors.append(f"{tag}.mandate: mandato solo da fonte esaminata e datata (non da dichiarazione)")

        fit = v.get("fit")
        if not isinstance(fit, dict) or any(fit.get(c) not in MATCH for c in CRITERIA):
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
            vals = [fit[c] for c in CRITERIA]
            expected = "compatibile" if all(x == "si" for x in vals) else "non_compatibile" if "no" in vals else "non_noto"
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
        if status == "VERIFICATO" and not mandate_known:
            errors.append(f"{tag}: VERIFICATO richiede il mandato noto da fonte esaminata (altrimenti DICHIARATO o DA_CONFERMARE)")
        if status != "VERIFICATO":
            gaps = v.get("gaps")
            if not isinstance(gaps, list) or not gaps or not all(_text(g) for g in gaps):
                errors.append(f"{tag}.gaps: lacune e verifiche richieste per un investitore non verificato")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_scouting.py <scheda.json>", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"FAIL: {exc}")
        return 1
    errors = validate(doc)
    for e in errors:
        print("ERRORE:", e)
    print("PASS" if not errors else f"FAIL: {len(errors)} errori")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
