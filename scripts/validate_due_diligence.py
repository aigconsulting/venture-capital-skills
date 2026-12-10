#!/usr/bin/env python3
"""Valida un piano di due diligence (aree, documenti richiesti con stato, red flag, conflitti).

Controlla forma e coerenza, non la qualità della società né l'esito di un'operazione.
Regole: campi non forniti null (mai segnaposto); cinque aree sempre presenti; stato del documento
ricevuto/esaminato/mancante coerente con examined, data e stato del vocabolario; VERIFICATO solo con documento
esaminato e datato (una dichiarazione in chat è al massimo DICHIARATO con riferimento); red flag solo se
supportata da almeno un documento esaminato; CONFLITTO_FONTI solo con due documenti esaminati distinti e value null;
priorità solo PROPOSTA (o DECISIONE_APPROVATA con riferimento); documento non citato dall'utente
(origin proposto_dalla_skill) solo mancante/MANCANTE; aree vuote solo con BLOCCATO_DA_DATI; id citati nei testi esistenti; COMPLETO incompatibile con soggetto o perimetro
ignoto, documenti non esaminati o mancanti, conflitti aperti; nessun giudizio di investibilità, punteggio o garanzia.
"""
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
AREAS = ("legale", "finanziaria", "tecnica", "commerciale", "team")
DOC_STATES = {"ricevuto", "esaminato", "mancante"}
SOURCES = {"documento", "dichiarazione"}
PRIORITIES = {"alta", "media", "bassa"}
NOTE_STATUSES = {"DICHIARATO", "IPOTESI", "DA_CONFERMARE"}
ORIGINS = {"citato_dall_utente", "proposto_dalla_skill"}
ID_REF_RE = re.compile(r"\b(?:DOC|RF|CF|NOTA)-\d{2,}\b")
FORBIDDEN_KEYS = {
    "investibilita", "investability", "investibile", "score", "punteggio", "rating", "ranking",
    "giudizio", "verdict", "go_no_go", "raccomandazione", "recommendation", "investment_decision",
    "probabilita", "probability", "garanzia", "parere", "valutazione", "valuation",
}
PLACEHOLDERS = {
    "non indicato", "non indicata", "n.d.", "nd", "n/a", "na", "tbd", "todo", "xxx", "???", "?", "-", "--",
    "da definire", "ignoto", "ignota", "unknown", "non disponibile", "non noto", "non nota",
}
VERDICT_RE = re.compile(r"\b(non\s+)?investibil|\bgo/no[- ]?go\b", re.IGNORECASE)
DOC_RE = re.compile(r"^DOC-\d{2,}$")
RF_RE = re.compile(r"^RF-\d{2,}$")
CF_RE = re.compile(r"^CF-\d{2,}$")
NOTE_RE = re.compile(r"^NOTA-\d{2,}$")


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


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessun giudizio di investibilità, punteggio, parere o garanzia)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, str):
        if node.strip().lower() in PLACEHOLDERS:
            errors.append(f"{path}: segnaposto non ammesso (usare null se il dato non è fornito)")
        elif VERDICT_RE.search(node):
            errors.append(f"{path}: giudizio di investibilità non ammesso")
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
    for f in ("company", "jurisdiction", "transaction_type", "stage"):
        if not _text_or_null(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    as_of = ctx.get("as_of")
    if not _full_date(as_of):
        errors.append("context.as_of: data ISO richiesta")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO":
        if not _text(doc.get("outcome_reason")):
            errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
        if not _text_list(doc.get("gaps")):
            errors.append("gaps: lacune e verifiche richieste per un esito non COMPLETO")
    subject_unknown = ctx.get("company") is None or ctx.get("transaction_type") is None

    # aree
    applicable = {}
    al = doc.get("areas")
    if not isinstance(al, list):
        errors.append("areas: elenco richiesto con le cinque aree")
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
        errors.append("areas: le cinque aree sono sempre registrate; l'elenco può essere vuoto solo con BLOCCATO_DA_DATI (società o operazione ignote)")
    if al and set(applicable) != set(AREAS):
        errors.append(f"areas: tutte e cinque le aree richieste (mancano {sorted(set(AREAS) - set(applicable))})")

    # documenti
    docs = {}
    dl = doc.get("documents")
    if not isinstance(dl, list):
        errors.append("documents: elenco richiesto (anche vuoto)")
        dl = []
    for n, d in enumerate(dl):
        did = d.get("id") if isinstance(d, dict) else None
        tag = did if isinstance(did, str) else f"documents[{n}]"
        if not isinstance(d, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(did, str) or not DOC_RE.match(did):
            errors.append(f"{tag}: id nel formato DOC-nn")
        elif did in docs:
            errors.append(f"{tag}: id duplicato")
        docs[did] = d
        if d.get("area") not in AREAS:
            errors.append(f"{tag}.area: una tra {list(AREAS)}")
        elif applicable.get(d["area"]) is False:
            errors.append(f"{tag}.area: area non applicabile, nessun documento richiesto")
        if not _text(d.get("title")):
            errors.append(f"{tag}.title: richiesto")
        if d.get("source") not in SOURCES:
            errors.append(f"{tag}.source: uno tra {sorted(SOURCES)}")
        status, state = d.get("status"), d.get("state")
        if status not in STATUSES:
            errors.append(f"{tag}.status: fuori dal vocabolario comune")
        if d.get("date") is not None and not _full_date(d.get("date")):
            errors.append(f"{tag}.date: data ISO oppure null")
        elif _full_date(d.get("date")) and _full_date(as_of) and d["date"] > as_of:
            errors.append(f"{tag}.date: successiva alla data di analisi")
        if not isinstance(d.get("examined"), bool):
            errors.append(f"{tag}.examined: true o false")
        if not _text_or_null(d.get("ref")) or not _text_or_null(d.get("reference")):
            errors.append(f"{tag}: ref e reference testo oppure null")
        _priority(tag, d, errors)
        if d.get("origin") not in ORIGINS:
            errors.append(f"{tag}.origin: uno tra {sorted(ORIGINS)} (citato dall'utente oppure documento proposto da richiedere)")
        elif d["origin"] == "proposto_dalla_skill" and (status not in ("MANCANTE", "NON_APPLICABILE") or state not in ("mancante", None) or d.get("examined") is not False):
            errors.append(f"{tag}: un documento non citato dall'utente (proposto_dalla_skill) è solo da richiedere: state mancante, status MANCANTE, mai ricevuto, esaminato o dichiarato")

        if status == "NON_APPLICABILE":
            if state is not None or d.get("examined") is True or not _text(d.get("reason")):
                errors.append(f"{tag}: NON_APPLICABILE richiede state null, examined false e reason")
            continue
        if state not in DOC_STATES:
            errors.append(f"{tag}.state: uno tra {sorted(DOC_STATES)} (null solo con NON_APPLICABILE)")
            continue
        if state == "esaminato":
            if d.get("source") != "documento" or d.get("examined") is not True or not _text(d.get("ref")) or not _full_date(d.get("date")):
                errors.append(f"{tag}: esaminato richiede source documento, examined true, ref e data ISO")
            if status != "VERIFICATO":
                errors.append(f"{tag}: un documento esaminato e datato è VERIFICATO")
        else:
            if d.get("examined") is True:
                errors.append(f"{tag}: examined true solo con state esaminato")
            if status == "VERIFICATO":
                errors.append(f"{tag}: VERIFICATO richiede un documento esaminato e datato (una dichiarazione in chat non basta)")
        if state == "ricevuto":
            if d.get("source") != "documento" or not _text(d.get("ref")):
                errors.append(f"{tag}: ricevuto richiede source documento e ref del file")
            if status != "DA_CONFERMARE":
                errors.append(f"{tag}: ricevuto ma non ancora esaminato è DA_CONFERMARE")
        if state == "mancante":
            if d.get("ref") is not None or d.get("date") is not None:
                errors.append(f"{tag}: mancante non ha ref né data (null)")
            if status not in ("MANCANTE", "DICHIARATO", "NON_VERIFICABILE"):
                errors.append(f"{tag}: mancante è MANCANTE, DICHIARATO (citato dall'utente, non fornito) o NON_VERIFICABILE")
            if status == "DICHIARATO" and not _text(d.get("reference")):
                errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (messaggio e data)")

    def examined_ids(ids, tag, label):
        ok = isinstance(ids, list) and ids and all(isinstance(x, str) and x in docs for x in ids) and len(set(ids)) == len(ids)
        if not ok:
            errors.append(f"{tag}.document_ids: {label}")
            return None
        if any(docs[x].get("state") != "esaminato" or docs[x].get("status") != "VERIFICATO" for x in ids):
            errors.append(f"{tag}.document_ids: solo documenti esaminati e datati (state esaminato)")
            return None
        return ids

    # red flag
    rl = doc.get("red_flags")
    if not isinstance(rl, list):
        errors.append("red_flags: elenco richiesto (anche vuoto)")
        rl = []
    seen = set()
    for n, r in enumerate(rl):
        rid = r.get("id") if isinstance(r, dict) else None
        tag = rid if isinstance(rid, str) else f"red_flags[{n}]"
        if not isinstance(r, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(rid, str) or not RF_RE.match(rid) or rid in seen:
            errors.append(f"{tag}: id univoco nel formato RF-nn")
        seen.add(rid)
        if r.get("area") not in AREAS:
            errors.append(f"{tag}.area: una tra {list(AREAS)}")
        if not _text(r.get("description")):
            errors.append(f"{tag}.description: richiesta")
        examined_ids(r.get("document_ids"), tag, "red flag solo se supportata da almeno un documento esaminato (id presenti in documents)")
        if r.get("status") != "VERIFICATO":
            errors.append(f"{tag}.status: VERIFICATO (la red flag deriva da un documento esaminato); senza documento è una nota IPOTESI/DICHIARATO")
        if r.get("priority") is None:
            errors.append(f"{tag}.priority: priorità PROPOSTA richiesta")
        _priority(tag, r, errors)

    # conflitti
    cl = doc.get("conflicts")
    if not isinstance(cl, list):
        errors.append("conflicts: elenco richiesto (anche vuoto)")
        cl = []
    for n, c in enumerate(cl):
        cid = c.get("id") if isinstance(c, dict) else None
        tag = cid if isinstance(cid, str) else f"conflicts[{n}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(cid, str) or not CF_RE.match(cid):
            errors.append(f"{tag}: id nel formato CF-nn")
        if c.get("status") != "CONFLITTO_FONTI":
            errors.append(f"{tag}.status: CONFLITTO_FONTI")
        if c.get("value") is not None:
            errors.append(f"{tag}.value: null (il conflitto non si risolve scegliendo un valore)")
        if not _text(c.get("topic")):
            errors.append(f"{tag}.topic: richiesto")
        ids = examined_ids(c.get("document_ids"), tag, "almeno due documenti distinti presenti in documents")
        if ids is not None and len(ids) < 2:
            errors.append(f"{tag}.document_ids: CONFLITTO_FONTI richiede almeno due documenti esaminati distinti")

    # note non supportate
    nl = doc.get("unsupported_notes")
    if not isinstance(nl, list):
        errors.append("unsupported_notes: elenco richiesto (anche vuoto)")
        nl = []
    for n, x in enumerate(nl):
        tag = x.get("id") if isinstance(x, dict) and isinstance(x.get("id"), str) else f"unsupported_notes[{n}]"
        if not isinstance(x, dict) or not NOTE_RE.match(str(x.get("id"))):
            errors.append(f"{tag}: oggetto con id NOTA-nn")
            continue
        if not _text(x.get("text")):
            errors.append(f"{tag}.text: richiesto")
        if x.get("status") not in NOTE_STATUSES:
            errors.append(f"{tag}.status: uno tra {sorted(NOTE_STATUSES)} (non è una red flag senza documento esaminato)")
        if not _text(x.get("reference")):
            errors.append(f"{tag}.reference: riferimento richiesto (messaggio e data)")
        figs = x.get("figures")
        if figs is not None:
            if not isinstance(figs, list) or not figs:
                errors.append(f"{tag}.figures: elenco non vuoto oppure assente")
                figs = []
            for k, f in enumerate(figs):
                if not isinstance(f, dict) or not _text(f.get("what")) or not _text(f.get("source")):
                    errors.append(f"{tag}.figures[{k}]: oggetto con what e source (documento citato) testuali")
                    continue
                amt = f.get("amount")
                if amt is not None and (isinstance(amt, bool) or not isinstance(amt, (int, float)) or not math.isfinite(amt)):
                    errors.append(f"{tag}.figures[{k}].amount: numero finito oppure null (mai testo né segnaposto)")
                if not _text_or_null(f.get("currency")) or not _text_or_null(f.get("period")):
                    errors.append(f"{tag}.figures[{k}]: currency e period testo oppure null se non dichiarati (non si deducono)")

    if not isinstance(doc.get("pending_decisions"), list):
        errors.append("pending_decisions: elenco richiesto (anche vuoto)")

    # id citati nei testi liberi: devono esistere
    known = set(docs) | {r.get("id") for r in rl if isinstance(r, dict)} | {c.get("id") for c in cl if isinstance(c, dict)} | {x.get("id") for x in nl if isinstance(x, dict)}
    texts = [doc.get("outcome_reason")] + (doc.get("gaps") if isinstance(doc.get("gaps"), list) else []) + (doc.get("pending_decisions") if isinstance(doc.get("pending_decisions"), list) else [])
    for t in texts:
        for ref_id in ID_REF_RE.findall(t if isinstance(t, str) else ""):
            if ref_id not in known:
                errors.append(f"{ref_id}: citato in outcome_reason, gaps o pending_decisions ma non presente nella scheda")

    # coerenza esito
    n_exam = sum(1 for d in docs.values() if d.get("state") == "esaminato")
    if outcome == "BLOCCATO_DA_DATI" and not subject_unknown:
        errors.append("BLOCCATO_DA_DATI non ammesso se soggetto e operazione sono noti (usare PARZIALE o BLOCCATO_DA_FONTI)")
    if subject_unknown and outcome in ("PARZIALE", "COMPLETO", "BLOCCATO_DA_FONTI"):
        errors.append("società o tipo di operazione ignoti: l'esito è BLOCCATO_DA_DATI")
    if outcome == "BLOCCATO_DA_FONTI" and n_exam:
        errors.append("BLOCCATO_DA_FONTI incompatibile con documenti esaminati (usare PARZIALE)")
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI") and (rl or cl):
        errors.append("esito bloccato: nessuna red flag né conflitto senza documenti esaminati sufficienti")
    if outcome == "COMPLETO":
        if ctx.get("jurisdiction") is None:
            errors.append("COMPLETO incompatibile con giurisdizione ignota")
        if not any(v for v in applicable.values()):
            errors.append("COMPLETO richiede almeno un'area applicabile")
        if cl:
            errors.append("COMPLETO incompatibile con conflitti tra fonti aperti")
        for name, ok in applicable.items():
            if ok and not any(d.get("area") == name and d.get("state") == "esaminato" for d in docs.values()):
                errors.append(f"COMPLETO: l'area {name} non ha alcun documento esaminato")
        for did, d in docs.items():
            if d.get("status") != "NON_APPLICABILE" and d.get("state") != "esaminato":
                errors.append(f"COMPLETO: {did} non esaminato (stato {d.get('state')})")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_due_diligence.py <piano.json>", file=sys.stderr)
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
