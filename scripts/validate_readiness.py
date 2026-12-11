#!/usr/bin/env python3
"""Valida una scheda di investment readiness (evidenze, metriche dichiarate o verificate, lacune).

Controlla forma e coerenza, non la qualità della società né la probabilità di un round.
Regole: campi non forniti null (mai segnaposto né 0 inventato); sette aree sempre presenti (non applicabile solo con
motivo); evidenze con stato ricevuto/esaminato/mancante coerente con examined, data e stato del vocabolario;
VERIFICATO solo con evidenza esaminata e datata (una dichiarazione in chat è al massimo DICHIARATO con riferimento);
metriche con valore, unità, periodo e fonte in campi separati (cifre mai nel nome); CONFLITTO_FONTI solo con due evidenze
esaminate distinte e value null; elementi non citati dall'utente (origin proposto_dalla_skill) solo da richiedere;
IPOTESI solo con ipotesi esplicite; aree vuote solo con BLOCCATO_DA_DATI; id citati esistenti; COMPLETO incompatibile
con soggetto o perimetro ignoto, mandato non noto, evidenze non esaminate o mancanti, metriche non verificate;
nessuna valutazione, stima di valutazione, probabilità di round, punteggio o giudizio di finanziabilità.
"""
import calendar
import json
import math
import re
import sys
from datetime import date

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
AREAS = ("business_model", "traction", "metriche", "governance", "proprieta_intellettuale", "fabbisogno", "runway")
EV_STATES = {"ricevuto", "esaminato", "mancante"}
SOURCES = {"documento", "dichiarazione"}
PRIORITIES = {"alta", "media", "bassa"}
ORIGINS = {"citato_dall_utente", "proposto_dalla_skill"}
METRIC_STATUSES = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI", "IPOTESI", "MANCANTE", "NON_APPLICABILE"}
MANDATE_STATUSES = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE"}
ID_REF_RE = re.compile(r"\b(?:EV|MET|IPO)-\d{2,}\b")
FORBIDDEN_KEYS = {
    "score", "punteggio", "rating", "ranking", "giudizio", "verdict", "readiness_score", "go_no_go",
    "raccomandazione", "recommendation", "probabilita", "probability", "round_probability", "garanzia", "parere",
    "valutazione", "valuation", "pre_money", "post_money", "finanziabilita", "fundability", "investibilita",
}
PLACEHOLDERS = {
    "non indicato", "non indicata", "n.d.", "nd", "n/a", "na", "tbd", "todo", "xxx", "???", "?", "-", "--",
    "da definire", "ignoto", "ignota", "unknown", "non disponibile", "non noto", "non nota",
}
VERDICT_RE = re.compile(r"\b(non\s+)?finanziabil|\bfundab|\binvestment[- ]ready|\bround[- ]ready|\b(non\s+)?pront[ao]\s+(per|al)\s+(il\s+)?round|\bprobabilit[àa]\s+di\s+(chiusura|successo|round)", re.IGNORECASE)
AMOUNT_RE = re.compile(r"\d[\d.,]*\s*(€|eur\b|euro\b|usd\b|\$|%|mln\b|milion|mila\b|k\b|mesi\b|anni\b)|(€|\$)\s*\d", re.IGNORECASE)
EV_RE = re.compile(r"^EV-\d{2,}$")
MET_RE = re.compile(r"^MET-\d{2,}$")
IPO_RE = re.compile(r"^IPO-\d{2,}$")
PARTIAL_DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")


def _bounds(v):
    """Intervallo (primo, ultimo giorno) di una data YYYY, YYYY-MM o YYYY-MM-DD; None se non valida."""
    if not isinstance(v, str) or not PARTIAL_DATE_RE.match(v):
        return None
    try:
        parts = [int(x) for x in v.split("-")]
        if len(parts) == 3:
            d = date(*parts)
            return d, d
        if len(parts) == 2:
            return date(parts[0], parts[1], 1), date(parts[0], parts[1], calendar.monthrange(parts[0], parts[1])[1])
        return date(parts[0], 1, 1), date(parts[0], 12, 31)
    except ValueError:
        return None


def _full_date(v):
    try:
        date.fromisoformat(v)
        return True
    except (TypeError, ValueError):
        return False


def _text(v):
    return isinstance(v, str) and v.strip() != "" and v.strip().lower() not in PLACEHOLDERS


def _text_or_null(v):
    return v is None or _text(v)


def _text_list(v):
    return isinstance(v, list) and bool(v) and all(_text(x) for x in v)


def _number_or_null(v):
    return v is None or (not isinstance(v, bool) and isinstance(v, (int, float)) and math.isfinite(v))


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna valutazione, stima di valutazione, probabilità di round, punteggio o parere)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, str):
        if node.strip().lower() in PLACEHOLDERS:
            errors.append(f"{path}: segnaposto non ammesso (usare null se il dato non è fornito)")
        elif VERDICT_RE.search(node):
            errors.append(f"{path}: giudizio di finanziabilità o probabilità di round non ammesso")
    elif isinstance(node, float) and not math.isfinite(node):
        errors.append(f"{path}: numero non finito")


def _priority(tag, obj, errors):
    p, ps = obj.get("priority"), obj.get("priority_status")
    if p is None and ps is None:
        return
    if p not in PRIORITIES:
        errors.append(f"{tag}.priority: uno tra {sorted(PRIORITIES)} oppure null")
    if ps not in ("PROPOSTA", "DECISIONE_APPROVATA"):
        errors.append(f"{tag}.priority_status: la priorità è PROPOSTA (o DECISIONE_APPROVATA con riferimento), non un dato accertato")
    elif ps == "DECISIONE_APPROVATA" and not _text(obj.get("approval_ref")):
        errors.append(f"{tag}.approval_ref: DECISIONE_APPROVATA richiede chi ha approvato e quando")


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("company", "jurisdiction", "stage", "objective"):
        if not _text_or_null(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    as_of = ctx.get("as_of")
    if not _full_date(as_of):
        errors.append("context.as_of: data ISO richiesta")
    as_of_d = date.fromisoformat(as_of) if _full_date(as_of) else None

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO":
        if not _text(doc.get("outcome_reason")):
            errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
        if not _text_list(doc.get("gaps")):
            errors.append("gaps: lacune e verifiche richieste per un esito non COMPLETO")
    subject_unknown = ctx.get("company") is None or ctx.get("stage") is None

    # aree
    applicable = {}
    al = doc.get("areas")
    if not isinstance(al, list):
        errors.append("areas: elenco richiesto con le sette aree")
        al = []
    for a in al:
        name = a.get("area") if isinstance(a, dict) else None
        if name not in AREAS or name in applicable:
            errors.append(f"areas: area ammessa una sola volta tra {list(AREAS)}")
            continue
        if not isinstance(a.get("applicable"), bool):
            errors.append(f"areas.{name}.applicable: true o false")
            continue
        applicable[name] = a["applicable"]
        if a["applicable"] is False and not _text(a.get("reason")):
            errors.append(f"areas.{name}.reason: motivo richiesto per un'area non applicabile")
        if a["applicable"] is True and a.get("reason") is not None:
            errors.append(f"areas.{name}.reason: null per un'area applicabile")
    if not al and outcome != "BLOCCATO_DA_DATI":
        errors.append("areas: le sette aree sono sempre registrate; l'elenco può essere vuoto solo con BLOCCATO_DA_DATI (società o stadio ignoti)")
    if al and set(applicable) != set(AREAS):
        errors.append(f"areas: tutte e sette le aree richieste (mancano {sorted(set(AREAS) - set(applicable))})")

    # evidenze
    evs = {}
    el = doc.get("evidence")
    if not isinstance(el, list):
        errors.append("evidence: elenco richiesto (anche vuoto)")
        el = []
    for n, d in enumerate(el):
        did = d.get("id") if isinstance(d, dict) else None
        tag = did if isinstance(did, str) else f"evidence[{n}]"
        if not isinstance(d, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(did, str) or not EV_RE.match(did):
            errors.append(f"{tag}: id nel formato EV-nn")
        elif did in evs:
            errors.append(f"{tag}: id duplicato")
        evs[did] = d
        if d.get("area") not in AREAS:
            errors.append(f"{tag}.area: una tra {list(AREAS)}")
        elif applicable.get(d["area"]) is False:
            errors.append(f"{tag}.area: area non applicabile, nessuna evidenza richiesta")
        if not _text(d.get("title")):
            errors.append(f"{tag}.title: richiesto")
        if d.get("source") not in SOURCES:
            errors.append(f"{tag}.source: uno tra {sorted(SOURCES)}")
        status, state = d.get("status"), d.get("state")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")
        dt = d.get("date")
        if dt is not None:
            b = _bounds(dt)
            if b is None:
                errors.append(f"{tag}.date: data YYYY-MM-DD, YYYY-MM, YYYY oppure null (mai testo libero)")
            elif as_of_d and b[0] > as_of_d:
                errors.append(f"{tag}.date: successiva alla data di analisi")
        if not isinstance(d.get("examined"), bool):
            errors.append(f"{tag}.examined: true o false")
        if not _text_or_null(d.get("ref")) or not _text_or_null(d.get("reference")):
            errors.append(f"{tag}: ref e reference testo oppure null")
        _priority(tag, d, errors)
        if d.get("origin") not in ORIGINS:
            errors.append(f"{tag}.origin: uno tra {sorted(ORIGINS)} (citato dall'utente oppure evidenza proposta da richiedere)")
        elif d["origin"] == "proposto_dalla_skill" and (status not in ("MANCANTE", "NON_APPLICABILE") or state not in ("mancante", None) or d.get("examined") is not False):
            errors.append(f"{tag}: un'evidenza non citata dall'utente (proposto_dalla_skill) è solo da richiedere: state mancante, status MANCANTE, mai ricevuta, esaminata o dichiarata")

        if status == "NON_APPLICABILE":
            if state is not None or d.get("examined") is True or not _text(d.get("reason")):
                errors.append(f"{tag}: NON_APPLICABILE richiede state null, examined false e reason")
            continue
        if state not in EV_STATES:
            errors.append(f"{tag}.state: uno tra {sorted(EV_STATES)} (null solo con NON_APPLICABILE)")
            continue
        if state == "esaminato":
            if d.get("source") != "documento" or d.get("examined") is not True or not _text(d.get("ref")) or _bounds(dt) is None:
                errors.append(f"{tag}: esaminato richiede source documento, examined true, ref e data")
            if status != "VERIFICATO":
                errors.append(f"{tag}: un'evidenza esaminata e datata è VERIFICATO")
        else:
            if d.get("examined") is True:
                errors.append(f"{tag}: examined true solo con state esaminato")
            if status == "VERIFICATO":
                errors.append(f"{tag}: VERIFICATO richiede un'evidenza esaminata e datata (una dichiarazione in chat non basta)")
        if state == "ricevuto":
            if d.get("source") != "documento" or not _text(d.get("ref")):
                errors.append(f"{tag}: ricevuto richiede source documento e ref del file")
            if status != "DA_CONFERMARE":
                errors.append(f"{tag}: ricevuto ma non ancora esaminato è DA_CONFERMARE")
        if state == "mancante":
            if d.get("ref") is not None or dt is not None:
                errors.append(f"{tag}: mancante non ha ref né data (null)")
            if status not in ("MANCANTE", "DICHIARATO", "NON_VERIFICABILE"):
                errors.append(f"{tag}: mancante è MANCANTE, DICHIARATO (citata dall'utente, non fornita) o NON_VERIFICABILE")
            if status == "DICHIARATO" and not _text(d.get("reference")):
                errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (messaggio e data)")

    def ev_ids(ids, tag, require_examined, minimum=1):
        ok = isinstance(ids, list) and all(isinstance(x, str) and x in evs for x in ids) and len(set(ids)) == len(ids)
        if not ok:
            errors.append(f"{tag}.evidence_ids: elenco di id presenti in evidence, senza duplicati")
            return None
        if len(ids) < minimum:
            errors.append(f"{tag}.evidence_ids: almeno {minimum} evidenza/e richiesta/e")
            return None
        if require_examined and any(evs[x].get("state") != "esaminato" for x in ids):
            errors.append(f"{tag}.evidence_ids: solo evidenze esaminate e datate (state esaminato)")
            return None
        return ids

    # ipotesi
    assumptions = {}
    il = doc.get("assumptions")
    if not isinstance(il, list):
        errors.append("assumptions: elenco richiesto (anche vuoto)")
        il = []
    for n, x in enumerate(il):
        iid = x.get("id") if isinstance(x, dict) else None
        tag = iid if isinstance(iid, str) else f"assumptions[{n}]"
        if not isinstance(x, dict) or not isinstance(iid, str) or not IPO_RE.match(iid) or iid in assumptions:
            errors.append(f"{tag}: oggetto con id univoco IPO-nn")
            continue
        assumptions[iid] = x
        if not _text(x.get("text")):
            errors.append(f"{tag}.text: richiesto")
        if x.get("status") != "IPOTESI":
            errors.append(f"{tag}.status: IPOTESI")
        if not _text(x.get("reference")):
            errors.append(f"{tag}.reference: riferimento richiesto (chi la formula, messaggio e data)")

    # mandato
    mandate = ctx.get("mandate")
    if mandate is not None:
        if not isinstance(mandate, dict) or not _text(mandate.get("text")):
            errors.append("context.mandate: null oppure oggetto con text, status, reference, evidence_ids")
            mandate = None
        else:
            if mandate.get("status") not in MANDATE_STATUSES:
                errors.append(f"context.mandate.status: uno tra {sorted(MANDATE_STATUSES)}")
            if not _text_or_null(mandate.get("reference")):
                errors.append("context.mandate.reference: testo oppure null")
            ids = ev_ids(mandate.get("evidence_ids", []), "context.mandate", mandate.get("status") == "VERIFICATO", 1 if mandate.get("status") == "VERIFICATO" else 0)
            if mandate.get("status") in ("DICHIARATO", "DA_CONFERMARE") and not _text(mandate.get("reference")):
                errors.append("context.mandate.reference: DICHIARATO e DA_CONFERMARE richiedono un riferimento (messaggio e data)")

    # metriche
    mets = {}
    ml = doc.get("metrics")
    if not isinstance(ml, list):
        errors.append("metrics: elenco richiesto (anche vuoto)")
        ml = []
    for n, m in enumerate(ml):
        mid = m.get("id") if isinstance(m, dict) else None
        tag = mid if isinstance(mid, str) else f"metrics[{n}]"
        if not isinstance(m, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(mid, str) or not MET_RE.match(mid):
            errors.append(f"{tag}: id nel formato MET-nn")
        elif mid in mets:
            errors.append(f"{tag}: id duplicato")
        mets[mid] = m
        area = m.get("area")
        if area not in AREAS:
            errors.append(f"{tag}.area: una tra {list(AREAS)}")
        elif applicable.get(area) is False:
            errors.append(f"{tag}.area: area non applicabile, nessuna metrica richiesta")
        if not _text(m.get("name")):
            errors.append(f"{tag}.name: richiesto")
        elif AMOUNT_RE.search(m["name"]):
            errors.append(f"{tag}.name: le cifre vanno in value, unit e periodo, non nel nome")
        if m.get("note") is not None and (not _text(m["note"]) or AMOUNT_RE.search(m["note"])):
            errors.append(f"{tag}.note: testo senza cifre (le cifre vanno in value, unit e periodo) oppure null")
        status, value = m.get("status"), m.get("value")
        if status not in METRIC_STATUSES:
            errors.append(f"{tag}.status: uno tra {sorted(METRIC_STATUSES)}")
        if not _number_or_null(value):
            errors.append(f"{tag}.value: numero finito oppure null (mai testo né segnaposto)")
        if value is None and m.get("unit") is not None:
            errors.append(f"{tag}.unit: null se value è null")
        if value is not None and not _text(m.get("unit")):
            errors.append(f"{tag}.unit: unità richiesta quando value è presente")
        if m.get("origin") not in ORIGINS:
            errors.append(f"{tag}.origin: uno tra {sorted(ORIGINS)}")
        elif m["origin"] == "proposto_dalla_skill" and (status not in ("MANCANTE", "NON_APPLICABILE") or value is not None):
            errors.append(f"{tag}: una metrica non citata dall'utente (proposto_dalla_skill) è solo da richiedere: MANCANTE, value null")
        ps, pe = m.get("period_start"), m.get("period_end")
        for k, v in (("period_start", ps), ("period_end", pe)):
            if v is not None and _bounds(v) is None:
                errors.append(f"{tag}.{k}: data YYYY-MM-DD, YYYY-MM, YYYY oppure null (mai testo libero)")
        if _bounds(ps) and _bounds(pe) and _bounds(ps)[0] > _bounds(pe)[1]:
            errors.append(f"{tag}: period_start successivo a period_end")
        if value is None and (ps is not None or pe is not None):
            errors.append(f"{tag}: periodo senza valore (null entrambi)")
        if not _text_or_null(m.get("reference")) or not _text_or_null(m.get("reason")):
            errors.append(f"{tag}: reference e reason testo oppure null")
        aids = m.get("assumption_ids", [])
        if not isinstance(aids, list) or any(a not in assumptions for a in aids):
            errors.append(f"{tag}.assumption_ids: id presenti in assumptions")
            aids = []
        eids = m.get("evidence_ids", [])
        if status == "VERIFICATO":
            if value is None:
                errors.append(f"{tag}: VERIFICATO richiede value")
            ev_ids(eids, tag, True)
        elif status == "CONFLITTO_FONTI":
            if value is not None:
                errors.append(f"{tag}.value: null (il conflitto non si risolve scegliendo un valore)")
            ev_ids(eids, tag, True, 2)
        else:
            ev_ids(eids, tag, False, 0)
        if status == "DICHIARATO":
            if value is None:
                errors.append(f"{tag}: DICHIARATO richiede value")
            if not _text(m.get("reference")):
                errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (messaggio e data)")
        if status == "DA_CONFERMARE" and not _text(m.get("reference")):
            errors.append(f"{tag}.reference: DA_CONFERMARE richiede il riferimento del dato citato")
        if status == "IPOTESI" and (not aids or value is None):
            errors.append(f"{tag}: IPOTESI richiede value e almeno un'ipotesi esplicita (assumption_ids)")
        if status == "MANCANTE" and (value is not None or eids or m.get("reference") is not None):
            errors.append(f"{tag}: MANCANTE ha value, reference ed evidence_ids vuoti (null/[])")
        if status == "NON_APPLICABILE" and (value is not None or not _text(m.get("reason"))):
            errors.append(f"{tag}: NON_APPLICABILE richiede value null e reason")

    for n, x in enumerate(doc.get("pending_decisions") if isinstance(doc.get("pending_decisions"), list) else []):
        if not _text(x):
            errors.append(f"pending_decisions[{n}]: testo richiesto")
    if not isinstance(doc.get("pending_decisions"), list):
        errors.append("pending_decisions: elenco richiesto (anche vuoto)")

    # id citati nei testi liberi
    known = set(evs) | set(mets) | set(assumptions)
    texts = [doc.get("outcome_reason")] + (doc.get("gaps") if isinstance(doc.get("gaps"), list) else []) + (doc.get("pending_decisions") if isinstance(doc.get("pending_decisions"), list) else [])
    for t in texts:
        for ref_id in ID_REF_RE.findall(t if isinstance(t, str) else ""):
            if ref_id not in known:
                errors.append(f"{ref_id}: citato in outcome_reason, gaps o pending_decisions ma non presente nella scheda")

    # coerenza esito
    n_exam = sum(1 for d in evs.values() if d.get("state") == "esaminato")
    provided = [m for m in mets.values() if m.get("status") in ("VERIFICATO", "DICHIARATO")]
    if outcome == "BLOCCATO_DA_DATI" and not subject_unknown:
        errors.append("BLOCCATO_DA_DATI non ammesso se società e stadio sono noti (usare PARZIALE o BLOCCATO_DA_FONTI)")
    if subject_unknown and outcome in ("PARZIALE", "COMPLETO", "BLOCCATO_DA_FONTI"):
        errors.append("società o stadio ignoti: l'esito è BLOCCATO_DA_DATI")
    if outcome == "BLOCCATO_DA_FONTI":
        if n_exam:
            errors.append("BLOCCATO_DA_FONTI incompatibile con evidenze esaminate (usare PARZIALE)")
        if provided:
            errors.append("BLOCCATO_DA_FONTI incompatibile con metriche VERIFICATO o DICHIARATO (usare PARZIALE)")
        if not any(d.get("origin") == "citato_dall_utente" and d.get("state") in ("ricevuto", "mancante") for d in evs.values()):
            errors.append("BLOCCATO_DA_FONTI richiede almeno un'evidenza citata dall'utente e non esaminata (ricevuta o mancante)")
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI") and any(m.get("status") in ("VERIFICATO", "CONFLITTO_FONTI") for m in mets.values()):
        errors.append("esito bloccato: nessuna metrica verificata o in conflitto senza evidenze esaminate sufficienti")
    if outcome == "COMPLETO":
        for f, label in (("jurisdiction", "giurisdizione"), ("objective", "obiettivo")):
            if ctx.get(f) is None:
                errors.append(f"COMPLETO incompatibile con {label} ignoto")
        if mandate is None or mandate.get("status") not in ("VERIFICATO", "DICHIARATO"):
            errors.append("COMPLETO richiede un mandato noto (VERIFICATO o DICHIARATO): la checklist dipende dal mandato")
        if not any(applicable.values()):
            errors.append("COMPLETO richiede almeno un'area applicabile")
        for name, ok in applicable.items():
            if ok and not any(d.get("area") == name and d.get("state") == "esaminato" for d in evs.values()):
                errors.append(f"COMPLETO: l'area {name} non ha alcuna evidenza esaminata")
        for did, d in evs.items():
            if d.get("status") != "NON_APPLICABILE" and d.get("state") != "esaminato":
                errors.append(f"COMPLETO: {did} non esaminata (stato {d.get('state')})")
        for mid, m in mets.items():
            if m.get("status") not in ("VERIFICATO", "NON_APPLICABILE"):
                errors.append(f"COMPLETO: {mid} {m.get('status')} (servono metriche VERIFICATO o NON_APPLICABILE)")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_readiness.py <scheda.json>", file=sys.stderr)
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
