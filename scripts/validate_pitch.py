#!/usr/bin/env python3
"""Valida la struttura di un pitch (sezioni, affermazioni con dati dichiarati o verificati, scaletta delle slide).

Controlla forma e coerenza, non la qualità del pitch né della società né l'esito di un round.
Regole: campi non forniti null (mai segnaposto né 0 inventato); dieci sezioni sempre presenti (non applicabile solo con
motivo); evidenze con stato ricevuto/esaminato/mancante coerente con examined, data e stato del vocabolario; VERIFICATO
solo con evidenza esaminata e datata (una dichiarazione in chat è al massimo DICHIARATO con riferimento); dati con valore,
unità, periodo e fonte in campi separati; TAM/SAM/SOM con metodo, altrimenti DA_CONFERMARE; proiezioni mai VERIFICATO e con
ipotesi esplicite; testimonianze in slide solo se VERIFICATO; contenuti non citati dall'utente (origin proposto_dalla_skill)
solo slot da richiedere; CONFLITTO_FONTI solo con due evidenze esaminate distinte e value null; scaletta sempre PROPOSTA;
sezioni vuote solo con BLOCCATO_DA_DATI; id citati esistenti; COMPLETO incompatibile con soggetto o perimetro ignoto,
evidenze non esaminate o mancanti, affermazioni non verificate o dichiarate; nessuna valutazione, stima di valutazione,
probabilità di round, punteggio o giudizio sul pitch.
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
SECTIONS = ("problema", "soluzione", "mercato", "concorrenza", "modello", "traction", "team", "proiezioni", "fabbisogno", "uso_fondi")
KINDS = {"dato", "testo", "testimonianza", "concorrente"}
MARKET_KINDS = ("TAM", "SAM", "SOM")
EV_STATES = {"ricevuto", "esaminato", "mancante"}
SOURCES = {"documento", "dichiarazione"}
PRIORITIES = {"alta", "media", "bassa"}
ORIGINS = {"citato_dall_utente", "proposto_dalla_skill"}
CLAIM_STATUSES = {"VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI", "IPOTESI", "MANCANTE", "NON_APPLICABILE"}
CONTENT_STATUSES = {"VERIFICATO", "DICHIARATO", "IPOTESI"}
ID_REF_RE = re.compile(r"\b(?:EV|CL|SL|IPO)-\d{2,}\b")
FORBIDDEN_KEYS = {
    "score", "punteggio", "rating", "ranking", "giudizio", "verdict", "readiness_score", "go_no_go",
    "raccomandazione", "recommendation", "probabilita", "probability", "round_probability", "garanzia", "parere",
    "valutazione", "valuation", "pre_money", "post_money", "finanziabilita", "fundability", "investibilita", "efficacia", "effectiveness", "appeal",
}
PLACEHOLDERS = {
    "non indicato", "non indicata", "n.d.", "nd", "n/a", "na", "tbd", "todo", "xxx", "???", "?", "-", "--",
    "da definire", "ignoto", "ignota", "unknown", "non disponibile", "non noto", "non nota",
}
VERDICT_RE = re.compile(r"\b(pitch|deck|presentazione)\s+(vincente|convincente|garantit[oa]|infallibile|perfett[oa])|\b(non\s+)?finanziabil|\bfundab|\binvestment[- ]ready|\bround[- ]ready|\b(non\s+)?pront[ao]\s+(per|al)\s+(il\s+)?round|\bprobabilit[àa]\s+di\s+(chiusura|successo|round)", re.IGNORECASE)
AMOUNT_RE = re.compile(r"\d[\d.,]*\s*(€|eur\b|euro\b|usd\b|\$|%|mln\b|milion|mila\b|k\b|mesi\b|anni\b)|(€|\$)\s*\d", re.IGNORECASE)
EV_RE = re.compile(r"^EV-\d{2,}$")
CL_RE = re.compile(r"^CL-\d{2,}$")
SL_RE = re.compile(r"^SL-\d{2,}$")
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


def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("company", "stage", "audience", "objective"):
        if not _text_or_null(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    dm = ctx.get("duration_minutes")
    if dm is not None and (isinstance(dm, bool) or not isinstance(dm, (int, float)) or not math.isfinite(dm) or dm <= 0):
        errors.append("context.duration_minutes: numero positivo oppure null")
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

    # sezioni
    applicable = {}
    sl = doc.get("sections")
    if not isinstance(sl, list):
        errors.append("sections: elenco richiesto con le dieci sezioni")
        sl = []
    for a in sl:
        name = a.get("section") if isinstance(a, dict) else None
        if name not in SECTIONS or name in applicable:
            errors.append(f"sections: sezione ammessa una sola volta tra {list(SECTIONS)}")
            continue
        if not isinstance(a.get("applicable"), bool):
            errors.append(f"sections.{name}.applicable: true o false")
            continue
        applicable[name] = a["applicable"]
        if a["applicable"] is False and not _text(a.get("reason")):
            errors.append(f"sections.{name}.reason: motivo richiesto per una sezione non applicabile")
        if a["applicable"] is True and a.get("reason") is not None:
            errors.append(f"sections.{name}.reason: null per una sezione applicabile")
    if not sl and outcome != "BLOCCATO_DA_DATI":
        errors.append("sections: le dieci sezioni sono sempre registrate; l'elenco può essere vuoto solo con BLOCCATO_DA_DATI (società o stadio ignoti)")
    if sl and set(applicable) != set(SECTIONS):
        errors.append(f"sections: tutte e dieci le sezioni richieste (mancano {sorted(set(SECTIONS) - set(applicable))})")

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
            return
        if len(ids) < minimum:
            errors.append(f"{tag}.evidence_ids: almeno {minimum} evidenza/e richiesta/e")
            return
        if require_examined and any(evs[x].get("state") != "esaminato" for x in ids):
            errors.append(f"{tag}.evidence_ids: solo evidenze esaminate e datate (state esaminato)")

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

    # affermazioni
    claims = {}
    cl = doc.get("claims")
    if not isinstance(cl, list):
        errors.append("claims: elenco richiesto (anche vuoto)")
        cl = []
    for n, c in enumerate(cl):
        cid = c.get("id") if isinstance(c, dict) else None
        tag = cid if isinstance(cid, str) else f"claims[{n}]"
        if not isinstance(c, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(cid, str) or not CL_RE.match(cid):
            errors.append(f"{tag}: id nel formato CL-nn")
        elif cid in claims:
            errors.append(f"{tag}: id duplicato")
        claims[cid] = c
        sec, kind, status, value, text = c.get("section"), c.get("kind"), c.get("status"), c.get("value"), c.get("text")
        if sec not in SECTIONS:
            errors.append(f"{tag}.section: una tra {list(SECTIONS)}")
        elif applicable.get(sec) is False:
            errors.append(f"{tag}.section: sezione non applicabile, nessuna affermazione richiesta")
        if kind not in KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(KINDS)}")
        if status not in CLAIM_STATUSES:
            errors.append(f"{tag}.status: uno tra {sorted(CLAIM_STATUSES)}")
        if not _text(c.get("label")):
            errors.append(f"{tag}.label: richiesto")
        elif kind == "dato" and AMOUNT_RE.search(c["label"]):
            errors.append(f"{tag}.label: le cifre vanno in value, unit e periodo, non nell'etichetta")
        if not _text_or_null(text):
            errors.append(f"{tag}.text: testo oppure null")
        elif _text(text) and kind in ("testo", "concorrente") and AMOUNT_RE.search(text):
            errors.append(f"{tag}.text: le cifre vanno in un'affermazione di tipo dato con value, unit e periodo")
        if not _number_or_null(value):
            errors.append(f"{tag}.value: numero finito oppure null (mai testo né segnaposto)")
        if kind == "dato":
            if text is not None:
                errors.append(f"{tag}.text: null per kind dato (il contenuto è in value e unit)")
            if value is None and c.get("unit") is not None:
                errors.append(f"{tag}.unit: null se value è null")
            if value is not None and not _text(c.get("unit")):
                errors.append(f"{tag}.unit: unità richiesta quando value è presente")
            content_ok = value is not None
        else:
            if value is not None or c.get("unit") is not None or c.get("period_start") is not None or c.get("period_end") is not None:
                errors.append(f"{tag}: value, unit e periodo solo per kind dato")
            content_ok = _text(text)
        if kind == "concorrente" and sec != "concorrenza":
            errors.append(f"{tag}: kind concorrente solo nella sezione concorrenza")
        ps, pe = c.get("period_start"), c.get("period_end")
        for k, v in (("period_start", ps), ("period_end", pe)):
            if v is not None and _bounds(v) is None:
                errors.append(f"{tag}.{k}: data YYYY-MM-DD, YYYY-MM, YYYY oppure null (mai testo libero)")
        if _bounds(ps) and _bounds(pe) and _bounds(ps)[0] > _bounds(pe)[1]:
            errors.append(f"{tag}: period_start successivo a period_end")
        if value is None and (ps is not None or pe is not None):
            errors.append(f"{tag}: periodo senza valore (null entrambi)")
        if not _text_or_null(c.get("reference")) or not _text_or_null(c.get("reason")) or not _text_or_null(c.get("method")):
            errors.append(f"{tag}: reference, reason e method testo oppure null")
        if c.get("origin") not in ORIGINS:
            errors.append(f"{tag}.origin: uno tra {sorted(ORIGINS)}")
        elif c["origin"] == "proposto_dalla_skill" and (status not in ("MANCANTE", "NON_APPLICABILE") or value is not None or text is not None):
            errors.append(f"{tag}: un contenuto non citato dall'utente (proposto_dalla_skill) è solo uno spazio da richiedere: MANCANTE, value e text null")
        # TAM/SAM/SOM
        mk = c.get("market_kind")
        if mk is not None:
            if mk not in MARKET_KINDS:
                errors.append(f"{tag}.market_kind: uno tra {list(MARKET_KINDS)} oppure null")
            if sec != "mercato" or kind != "dato":
                errors.append(f"{tag}: market_kind solo per un dato della sezione mercato")
            if value is not None and c.get("method") is None and status in CONTENT_STATUSES:
                errors.append(f"{tag}: {mk} con valore richiede il metodo (method); senza metodo è DA_CONFERMARE")
        elif c.get("method") is not None:
            errors.append(f"{tag}.method: solo con market_kind (TAM, SAM, SOM)")
        aids = c.get("assumption_ids", [])
        if not isinstance(aids, list) or any(a not in assumptions for a in aids):
            errors.append(f"{tag}.assumption_ids: id presenti in assumptions")
            aids = []
        eids = c.get("evidence_ids", [])
        if status == "VERIFICATO":
            if not content_ok:
                errors.append(f"{tag}: VERIFICATO richiede il contenuto (value per un dato, text per gli altri tipi)")
            ev_ids(eids, tag, True)
        elif status == "CONFLITTO_FONTI":
            if value is not None or text is not None:
                errors.append(f"{tag}: CONFLITTO_FONTI ha value e text null (il conflitto non si risolve scegliendo un valore)")
            ev_ids(eids, tag, True, 2)
        else:
            ev_ids(eids, tag, False, 0)
        if status in ("DICHIARATO", "IPOTESI") and not content_ok:
            errors.append(f"{tag}: {status} richiede il contenuto (value per un dato, text per gli altri tipi)")
        if status in ("DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE") and not _text(c.get("reference")):
            errors.append(f"{tag}.reference: {status} richiede un riferimento (messaggio e data)")
        if status == "IPOTESI" and not aids:
            errors.append(f"{tag}: IPOTESI richiede almeno un'ipotesi esplicita (assumption_ids)")
        if status == "MANCANTE" and (value is not None or text is not None or eids or c.get("reference") is not None):
            errors.append(f"{tag}: MANCANTE ha value, text, reference ed evidence_ids vuoti (null/[])")
        if status == "NON_APPLICABILE" and (value is not None or text is not None or not _text(c.get("reason"))):
            errors.append(f"{tag}: NON_APPLICABILE richiede value e text null e reason")
        if sec == "proiezioni":
            if status == "VERIFICATO":
                errors.append(f"{tag}: una proiezione non è VERIFICATO (è dichiarata dall'utente o un'ipotesi)")
            if value is not None and not aids:
                errors.append(f"{tag}: una proiezione con valore richiede almeno un'ipotesi esplicita (assumption_ids)")
        if kind == "testimonianza" and status in ("VERIFICATO", "DICHIARATO") and not content_ok:
            errors.append(f"{tag}: la testimonianza richiede il testo nelle parole della fonte")

    # coerenza TAM >= SAM >= SOM (solo dati con contenuto, stessa unità)
    order = {"TAM": 0, "SAM": 1, "SOM": 2}
    sized = [(c.get("market_kind"), c.get("value"), c.get("unit"), c.get("id")) for c in claims.values()
             if c.get("market_kind") in order and c.get("value") is not None and c.get("status") in CONTENT_STATUSES and isinstance(c.get("value"), (int, float))]
    for k1, v1, u1, i1 in sized:
        for k2, v2, u2, i2 in sized:
            if u1 == u2 and order[k1] < order[k2] and v1 < v2:
                errors.append(f"{i2}: {k2} maggiore di {k1} ({i1}) nella stessa unità: registrare come DA_CONFERMARE")

    # uso dei fondi in percentuale
    pct = [c.get("value") for c in claims.values() if c.get("section") == "uso_fondi" and c.get("kind") == "dato" and c.get("unit") == "%"
           and isinstance(c.get("value"), (int, float)) and not isinstance(c.get("value"), bool) and c.get("status") in CONTENT_STATUSES]
    if pct and sum(pct) > 100.0 + 1e-6:
        errors.append("uso_fondi: le voci in % superano il 100%")

    # scaletta
    slides = {}
    sdl = doc.get("slides")
    if not isinstance(sdl, list):
        errors.append("slides: elenco richiesto (anche vuoto)")
        sdl = []
    placed = set()
    for n, s in enumerate(sdl):
        sid = s.get("id") if isinstance(s, dict) else None
        tag = sid if isinstance(sid, str) else f"slides[{n}]"
        if not isinstance(s, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(sid, str) or not SL_RE.match(sid):
            errors.append(f"{tag}: id nel formato SL-nn")
        elif sid in slides:
            errors.append(f"{tag}: id duplicato")
        slides[sid] = s
        if s.get("position") != n + 1 or isinstance(s.get("position"), bool):
            errors.append(f"{tag}.position: numeri progressivi da 1, nell'ordine dell'elenco")
        if s.get("section") not in SECTIONS:
            errors.append(f"{tag}.section: una tra {list(SECTIONS)}")
        elif applicable.get(s["section"]) is False:
            errors.append(f"{tag}.section: sezione non applicabile, nessuna slide")
        if not _text(s.get("title")):
            errors.append(f"{tag}.title: richiesto")
        ids = s.get("claim_ids")
        if not isinstance(ids, list) or not ids or any(x not in claims for x in ids) or len(set(ids)) != len(ids):
            errors.append(f"{tag}.claim_ids: elenco non vuoto di id presenti in claims, senza duplicati")
            ids = []
        for x in ids:
            placed.add(x)
            if claims[x].get("section") != s.get("section"):
                errors.append(f"{tag}: {x} appartiene a un'altra sezione")
            if claims[x].get("kind") == "testimonianza" and claims[x].get("status") != "VERIFICATO":
                errors.append(f"{tag}: la testimonianza {x} entra in una slide solo se VERIFICATO")
        ps = s.get("status")
        if ps not in ("PROPOSTA", "DECISIONE_APPROVATA"):
            errors.append(f"{tag}.status: la scaletta è PROPOSTA (o DECISIONE_APPROVATA con riferimento)")
        elif ps == "DECISIONE_APPROVATA" and not _text(s.get("approval_ref")):
            errors.append(f"{tag}.approval_ref: DECISIONE_APPROVATA richiede chi ha approvato e quando")
    for cid, c in claims.items():
        if cid not in placed and not (c.get("kind") == "testimonianza" and c.get("status") != "VERIFICATO"):
            errors.append(f"{cid}: affermazione non collocata in alcuna slide (solo una testimonianza non VERIFICATO resta fuori dalla scaletta)")
    for name, ok in applicable.items():
        if ok and not any(s.get("section") == name for s in slides.values()):
            errors.append(f"sections.{name}: sezione applicabile senza slide")

    if not isinstance(doc.get("pending_decisions"), list):
        errors.append("pending_decisions: elenco richiesto (anche vuoto)")
    for n, x in enumerate(doc.get("pending_decisions") if isinstance(doc.get("pending_decisions"), list) else []):
        if not _text(x):
            errors.append(f"pending_decisions[{n}]: testo richiesto")

    # id citati nei testi liberi
    known = set(evs) | set(claims) | set(slides) | set(assumptions)
    texts = [doc.get("outcome_reason")] + (doc.get("gaps") if isinstance(doc.get("gaps"), list) else []) + (doc.get("pending_decisions") if isinstance(doc.get("pending_decisions"), list) else [])
    for t in texts:
        for ref_id in ID_REF_RE.findall(t if isinstance(t, str) else ""):
            if ref_id not in known:
                errors.append(f"{ref_id}: citato in outcome_reason, gaps o pending_decisions ma non presente nella scheda")

    # coerenza esito
    n_exam = sum(1 for d in evs.values() if d.get("state") == "esaminato")
    provided = [c for c in claims.values() if c.get("status") in ("VERIFICATO", "DICHIARATO")]
    if outcome == "BLOCCATO_DA_DATI" and not subject_unknown:
        errors.append("BLOCCATO_DA_DATI non ammesso se società e stadio sono noti (usare PARZIALE o BLOCCATO_DA_FONTI)")
    if subject_unknown and outcome in ("PARZIALE", "COMPLETO", "BLOCCATO_DA_FONTI"):
        errors.append("società o stadio ignoti: l'esito è BLOCCATO_DA_DATI")
    if outcome == "BLOCCATO_DA_FONTI":
        if n_exam:
            errors.append("BLOCCATO_DA_FONTI incompatibile con evidenze esaminate (usare PARZIALE)")
        if provided:
            errors.append("BLOCCATO_DA_FONTI incompatibile con affermazioni VERIFICATO o DICHIARATO (usare PARZIALE)")
        if not any(d.get("origin") == "citato_dall_utente" and d.get("state") in ("ricevuto", "mancante") for d in evs.values()):
            errors.append("BLOCCATO_DA_FONTI richiede almeno un'evidenza citata dall'utente e non esaminata (ricevuta o mancante)")
    if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI") and any(c.get("status") in ("VERIFICATO", "CONFLITTO_FONTI") for c in claims.values()):
        errors.append("esito bloccato: nessuna affermazione verificata o in conflitto senza evidenze esaminate sufficienti")
    if outcome == "COMPLETO":
        for f, label in (("audience", "destinatari"), ("objective", "obiettivo")):
            if ctx.get(f) is None:
                errors.append(f"COMPLETO incompatibile con {label} ignoti")
        if not any(applicable.values()):
            errors.append("COMPLETO richiede almeno una sezione applicabile")
        for name, ok in applicable.items():
            if ok and not any(c.get("section") == name and c.get("status") in ("VERIFICATO", "DICHIARATO") for c in claims.values()):
                errors.append(f"COMPLETO: la sezione {name} non ha alcuna affermazione VERIFICATO o DICHIARATO")
        for did, d in evs.items():
            if d.get("status") != "NON_APPLICABILE" and d.get("state") != "esaminato":
                errors.append(f"COMPLETO: {did} non esaminata (stato {d.get('state')})")
        for cid, c in claims.items():
            if c.get("status") not in ("VERIFICATO", "DICHIARATO", "NON_APPLICABILE"):
                errors.append(f"COMPLETO: {cid} {c.get('status')} (servono affermazioni VERIFICATO, DICHIARATO o NON_APPLICABILE)")
        if pct and abs(sum(pct) - 100.0) > 0.01:
            errors.append("COMPLETO: le voci dell'uso dei fondi in % non sommano al 100%")
    return errors


def main(argv):
    if len(argv) != 2:
        print("uso: validate_pitch.py <scheda.json>", file=sys.stderr)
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
