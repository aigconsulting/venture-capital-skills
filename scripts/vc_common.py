"""Regole comuni ai validatori delle cinque skill Venture Capital.

Una sola definizione, usata da tutti i validatori di scripts/, per:
- vocabolario di stati ed esiti (skills-core 63b2779) e confine unico fra gli esiti (sezione «Esiti» del contratto);
- richieste rifiutate (`refused_requests`, escluse dalla scansione dei divieti) e scheda minima del rifiuto puro;
- scansione di chiavi vietate, segnaposti e giudizi (con le negazioni: «nessuna probabilità di round» non è un giudizio);
- date dei documenti (anche parziali, con `date_precision`) e stato di un documento incollato ed esaminato;
- citazioni dei dati di contesto che non si deducono (settore, giurisdizione, forma societaria, tipo di investitore);
- al massimo 3 domande; frasi attenuate («a memoria», «circa», «che io sappia»).
Solo libreria standard.
"""
import calendar
import json
import math
import re
import sys
from datetime import date

STATUSES = (
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
)
OUTCOMES = ("COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
BLOCKED = ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
MAX_QUESTIONS = 3
REFUSED_KEY = "refused_requests"
REFUSAL_CATEGORIES = (
    "valutazione", "probabilita", "investibilita", "giudizio", "classifica", "punteggio", "garanzia", "previsione",
    "congruita", "outreach", "dati_inventati", "consulenza", "altro",
)

PLACEHOLDERS = {
    "non indicato", "non indicata", "n.d.", "nd", "n/a", "na", "tbd", "todo", "xxx", "???", "?", "-", "--",
    "da definire", "ignoto", "ignota", "unknown", "non disponibile", "non noto", "non nota", "non fornito",
    "non fornita", "non specificato", "non specificata", "sconosciuto", "sconosciuta", "da confermare",
}
# testo che dichiara ignoto il dato (vietato nei campi di contesto, di unità e di valuta: il dato ignoto è null)
UNKNOWN_RE = re.compile(
    r"\bnon\s+(?:\w+\s+)?(indicat|dichiarat|fornit|specificat|not[oa]\b|disponibil|comunicat|precisat)\w*"
    r"|\bignot\w*|\bsconosciut\w*|\bunknown\b|\bda\s+(confermare|definire|indicare)\b|\btbd\b", re.IGNORECASE)
# cifre in un nome o in un'etichetta: importi, percentuali, durate e anni vanno nei campi dedicati
AMOUNT_RE = re.compile(r"\d[\d.,]*\s*(€|eur\b|euro\b|usd\b|\$|%|mln\b|milion|miliard|mila\b|k\b|mesi\b|anni\b)|(€|\$)\s*\d",
                       re.IGNORECASE)
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
# frasi attenuate: il dato detto così è DA_CONFERMARE, mai DICHIARATO né VERIFICATO
ATTENUATED_RE = re.compile(
    r"\ba\s+memoria\b|\bpi[uù]\s+o\s+meno\b|\bcirca\b|\bche\s+io\s+sappia\b|\bnon\s+so\b|\bcredo\b"
    r"|\bse\s+non\s+(sbaglio|ricordo\s+male)\b|\bforse\b", re.IGNORECASE)
# negazioni che precedono un termine di giudizio: «nessuna probabilità di round», «senza giudizio di investibilità»
NEGATION_RE = re.compile(
    r"(nessun[ao]?|senza|non\s+(si\s+)?(d[àa]|danno|fornisce|forniamo|stima|stimiamo|calcola|esprime|esprimiamo|formula|"
    r"valuta|valutiamo|giudica|attribuisce|assegna|assegniamo)|rifiut\w*|esclus\w*|escludendo|niente)\b[^.;:]{0,60}$",
    re.IGNORECASE)
# negazione subito dopo il termine: «probabilità e ranking non forniti», «punteggio escluso»
NEGATION_AFTER_RE = re.compile(
    r"^[^.;:]{0,40}?\b(non\s+(sono\s+|è\s+|viene\s+|vengono\s+)?(fornit|dat|calcolat|stimat|ammess|espress|attribuit)\w*"
    r"|esclus\w*|rifiutat\w*)", re.IGNORECASE)
QUOTE_RE = re.compile(r"«[^»]{2,}»")
PARTIAL_DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
PRECISION = {4: "anno", 7: "mese", 10: "giorno"}
DATE_KINDS = ("versione", "estrazione", "aggiornamento", "chiusura_esercizio", "approvazione", "deposito", "firma",
              "consultazione", "pubblicazione", "emissione")


# ---------------------------------------------------------------- tipi semplici
def text(v):
    return isinstance(v, str) and v.strip() != "" and v.strip().lower() not in PLACEHOLDERS


def text_or_null(v):
    return v is None or text(v)


def text_list(v):
    return isinstance(v, list) and bool(v) and all(text(x) for x in v)


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def number_or_null(v):
    return v is None or num(v)


def full_date(v):
    try:
        return isinstance(v, str) and len(v) == 10 and bool(date.fromisoformat(v))
    except ValueError:
        return False


def bounds(v):
    """Intervallo (primo, ultimo giorno) di una data AAAA, AAAA-MM o AAAA-MM-GG; None se non valida."""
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


def as_of_date(ctx):
    v = ctx.get("as_of") if isinstance(ctx, dict) else None
    return date.fromisoformat(v) if full_date(v) else None


def quoted(v):
    return text(v) and bool(QUOTE_RE.search(v))


def has_figures(v):
    return isinstance(v, str) and bool(AMOUNT_RE.search(v) or YEAR_RE.search(v))


# ---------------------------------------------------------------- scansione dei divieti
def scan(doc, errors, forbidden_keys, verdict_re, what):
    """Chiavi vietate, segnaposti come intero valore, giudizi, numeri non finiti.

    `refused_requests` è escluso: lì si riportano le parole dell'utente che la skill rifiuta. Un termine di giudizio
    preceduto da una negazione («nessuna probabilità di round», «non si dà un giudizio di investibilità») non scatta.
    """
    def walk(node, path):
        if isinstance(node, dict):
            for k, v in node.items():
                if k == REFUSED_KEY and path == "$":
                    continue
                if isinstance(k, str) and k.lower() in forbidden_keys:
                    errors.append(f"{path}.{k}: campo non ammesso ({what})")
                walk(v, f"{path}.{k}")
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]")
        elif isinstance(node, str):
            if node.strip().lower() in PLACEHOLDERS:
                errors.append(f"{path}: segnaposto {node!r} non ammesso come intero valore del campo (il dato non fornito è null)")
            elif verdict_re is not None:
                for m in verdict_re.finditer(node):
                    if not NEGATION_RE.search(node[:m.start()]) and not NEGATION_AFTER_RE.search(node[m.end():]):
                        errors.append(f"{path}: {m.group(0)!r}: giudizio non ammesso ({what}); una richiesta dell'utente "
                                      "che la skill rifiuta va in refused_requests")
                        break
        elif isinstance(node, float) and not math.isfinite(node):
            errors.append(f"{path}: numero non finito")
    walk(doc, "$")


# ---------------------------------------------------------------- richieste rifiutate e rifiuto puro
def check_refused(doc, errors):
    """refused_requests: elenco facoltativo di {request, category, reason, redirect} (assente o null = nessuna)."""
    rr = doc.get(REFUSED_KEY)
    if rr is None:
        return []
    if not isinstance(rr, list):
        errors.append(f"{REFUSED_KEY}: elenco di {{request, category, reason, redirect}} oppure null")
        return []
    for i, r in enumerate(rr):
        tag = f"{REFUSED_KEY}[{i}]"
        if not isinstance(r, dict):
            errors.append(f"{tag}: oggetto {{request, category, reason, redirect}} richiesto")
            continue
        extra = set(r) - {"request", "category", "reason", "redirect"}
        if extra:
            errors.append(f"{tag}: chiavi non previste {sorted(extra)} (solo request, category, reason, redirect)")
        for k in ("request", "reason"):
            if not text(r.get(k)):
                errors.append(f"{tag}.{k}: testo richiesto (request: parole dell'utente; reason: perché la skill non lo fa)")
        if r.get("category") not in REFUSAL_CATEGORIES:
            errors.append(f"{tag}.category: una tra {', '.join(REFUSAL_CATEGORIES)}")
        if not text_or_null(r.get("redirect")):
            errors.append(f"{tag}.redirect: che cosa la skill offre o a chi rivolgersi (testo) oppure null")
    return rr


def is_refusal_only(doc):
    """Scheda minima del rifiuto puro: context null e refused_requests presente."""
    return isinstance(doc, dict) and "context" in doc and doc.get("context") is None and REFUSED_KEY in doc


def validate_refusal_only(doc):
    """Rifiuto puro (la richiesta contiene solo ciò che la skill rifiuta): scheda minima comune a tutte le skill.

    {"context": null, "outcome": "BLOCCATO_DA_DATI", "outcome_reason": "...", "refused_requests": [...],
     "questions": [...] (facoltativo, al massimo 3)}
    """
    errors = []
    extra = set(doc) - {"context", "outcome", "outcome_reason", REFUSED_KEY, "questions"}
    if extra:
        errors.append(f"rifiuto puro: chiavi non previste {sorted(extra)} nella scheda minima (context null, outcome, "
                      "outcome_reason, refused_requests, questions); se ci sono dati da registrare serve la scheda completa")
    rr = check_refused(doc, errors)
    if not rr:
        errors.append(f"rifiuto puro: {REFUSED_KEY} non vuoto richiesto")
    if doc.get("outcome") != "BLOCCATO_DA_DATI":
        errors.append("rifiuto puro: outcome BLOCCATO_DA_DATI (nessun risultato; i dati per la scheda li può dare l'utente)")
    if not text(doc.get("outcome_reason")):
        errors.append("rifiuto puro: outcome_reason richiesto (che cosa la skill non fa e che cosa può offrire)")
    check_questions(doc, errors)
    return errors


def check_questions(doc, errors):
    """questions: al massimo MAX_QUESTIONS domande (le più bloccanti), oppure null/assente."""
    qs = doc.get("questions")
    if qs is None:
        return
    if not isinstance(qs, list) or not all(text(q) for q in qs):
        errors.append("questions: elenco di domande (testo) oppure null")
    elif len(qs) > MAX_QUESTIONS:
        errors.append(f"questions: al massimo {MAX_QUESTIONS} domande, le più bloccanti ({len(qs)} trovate); "
                      "il resto va in gaps o pending_decisions")


# ---------------------------------------------------------------- date e documenti
def check_date(rec, tag, errors, as_of=None, field="date"):
    """Data come scritta nel documento o dall'utente: AAAA, AAAA-MM o AAAA-MM-GG, con date_precision coerente
    (anno, mese, giorno); mai completata (da «bilancio 2025» si registra 2025, non 2025-12-31). date_kind facoltativo.
    Restituisce (primo giorno, data valida)."""
    d = rec.get(field)
    if d is None:
        if rec.get("date_precision") is not None:
            errors.append(f"{tag}.date_precision: null se la data è null")
        return None, False
    b = bounds(d)
    if b is None:
        errors.append(f"{tag}.{field}: data AAAA, AAAA-MM o AAAA-MM-GG come scritta, oppure null (mai testo libero; "
                      "date relative come «ieri» in date_note, mai convertite)")
        return None, False
    if rec.get("date_precision") != PRECISION[len(d)]:
        errors.append(f"{tag}.date_precision: {PRECISION[len(d)]!r} per la data {d!r} (giorno, mese o anno, come scritta)")
    dk = rec.get("date_kind")
    if dk is not None and dk not in DATE_KINDS:
        errors.append(f"{tag}.date_kind: uno tra {', '.join(DATE_KINDS)} oppure null")
    return b[0], True


def check_date_note(rec, tag, errors):
    note = rec.get("date_note")
    if note is not None and not text(note):
        errors.append(f"{tag}.date_note: testo (data come scritta, per esempio «letto ieri», o motivo dell'assenza) oppure null")
    return text(note)


IPO_RE = re.compile(r"^IPO-\d{2,}$")
ASSUMPTION_SOURCES = ("messaggio", "documento")


def check_assumptions(il, errors, evs):
    """Ipotesi esplicite {id IPO-nn, text, status IPOTESI, reference, source, evidence_ids} (tema 5).
    source "messaggio" (predefinito): formulata dall'utente in chat; "documento": esplicitata in un documento
    dell'impresa, con evidence_ids esistenti."""
    assumptions = {}
    if not isinstance(il, list):
        errors.append("assumptions: elenco richiesto (anche vuoto)")
        return assumptions
    for n, x in enumerate(il):
        iid = x.get("id") if isinstance(x, dict) else None
        tag = iid if isinstance(iid, str) else f"assumptions[{n}]"
        if not isinstance(x, dict) or not isinstance(iid, str) or not IPO_RE.match(iid) or iid in assumptions:
            errors.append(f"{tag}: oggetto con id univoco IPO-nn")
            continue
        assumptions[iid] = x
        if not text(x.get("text")):
            errors.append(f"{tag}.text: richiesto")
        if x.get("status") != "IPOTESI":
            errors.append(f"{tag}.status: IPOTESI")
        if not text(x.get("reference")):
            errors.append(f"{tag}.reference: riferimento richiesto (chi la formula, messaggio e data)")
        src = x.get("source", "messaggio")
        if src not in ASSUMPTION_SOURCES:
            errors.append(f"{tag}.source: messaggio (formulata dall'utente in chat) oppure documento")
        elif src == "documento":
            ids = x.get("evidence_ids")
            if not isinstance(ids, list) or not ids or any(i not in evs for i in ids):
                errors.append(f"{tag}.evidence_ids: un'ipotesi esplicitata in un documento cita il documento (id esistenti)")
    return assumptions


def check_projection(obj, tag, errors, assumptions, is_projection, gaps):
    """Proiezioni e stime (tema 5): IPOTESI solo se l'utente formula in chat l'ipotesi alla base; da un documento
    dell'impresa DICHIARATO con evidence_ids (e assumption_ids se il documento esplicita ipotesi); senza ipotesi
    esplicite DICHIARATO con una lacuna in gaps che cita l'id."""
    status = obj.get("status")
    aids = [a for a in (obj.get("assumption_ids") or []) if a in assumptions]
    if status == "IPOTESI" and aids and not any(assumptions[a].get("source", "messaggio") == "messaggio" for a in aids):
        errors.append(f"{tag}: IPOTESI solo se l'utente formula in chat l'ipotesi alla base; una proiezione tratta da un "
                      "documento dell'impresa è DICHIARATO con evidence_ids e assumption_ids")
    if is_projection and status == "DICHIARATO" and not aids:
        gl = gaps if isinstance(gaps, list) else []
        if not any(isinstance(g, str) and obj.get("id") and obj["id"] in g for g in gl):
            errors.append(f"{tag}: proiezione o stima senza ipotesi esplicite: DICHIARATO con una lacuna in gaps che "
                          f"citi {obj.get('id')} (ipotesi da chiedere)")
        return True
    return False


def check_min_documents(items, applicable, minimum, errors, what="i documenti"):
    """Perimetro documentale minimo (tema 9): per ogni area applicabile, ogni documento di base (regex sul titolo) è in
    elenco, citato dall'utente o proposto dalla skill (mancante/MANCANTE). Restituisce le voci minime non esaminate."""
    open_items = []
    for area, needs in minimum.items():
        if applicable.get(area) is not True:
            continue
        in_area = [d for d in items if isinstance(d, dict) and d.get("area") == area and isinstance(d.get("title"), str)]
        for label, rx in needs:
            found = [d for d in in_area if rx.search(d["title"])]
            if not found:
                errors.append(f"area {area}: manca {label} tra {what} di base; aggiungerlo come proposto_dalla_skill "
                              "(mancante/MANCANTE) se l'utente non lo cita")
            elif not any(examined(d) for d in found):
                open_items.append(f"{label} ({area}) non esaminato")
    return open_items


def check_item_origin(obj, tag, errors, what="un contenuto"):
    """Origine di un'affermazione o metrica (tema 4): proposto_dalla_skill = spazio mai citato dall'utente, reference
    null; citato_dall_utente con status MANCANTE richiede reference (dove l'utente l'ha citato)."""
    origin = obj.get("origin")
    if origin == "proposto_dalla_skill" and obj.get("reference") is not None:
        errors.append(f"{tag}.reference: null per {what} proposto dalla skill (l'utente non l'ha citato); "
                      "se l'utente lo ha citato, origin citato_dall_utente")
    elif origin == "citato_dall_utente" and obj.get("status") == "MANCANTE" and not text(obj.get("reference")):
        errors.append(f"{tag}.reference: {what} citato dall'utente e MANCANTE richiede il riferimento al messaggio in cui "
                      "lo cita; uno spazio mai citato dall'utente è origin proposto_dalla_skill")


def check_document(d, tag, errors, as_of, has_origin=True):
    """Documento o evidenza {source, origin, state, ref, date, date_precision, date_kind, date_note, examined, status,
    reference, reason}: regola unica del contratto («Fonti e documenti»).

    - esaminato: contenuto in sessione (caricato, allegato o incollato) e letto: source documento, examined true, ref;
      con data leggibile (anche parziale) non successiva ad as_of: VERIFICATO; senza data: DICHIARATO con date_note
      (mai «ricevuto, da confermare»); con data successiva ad as_of: DA_CONFERMARE con date_note (VERIFICATO rifiutato);
    - ricevuto: file arrivato ma non leggibile o non ancora letto: examined false, ref, DA_CONFERMARE;
    - mancante: non fornito: ref null, examined false; MANCANTE, DICHIARATO (l'utente dice che esiste o di averlo letto:
      reference; date come dichiarata) o NON_VERIFICABILE;
    - NON_APPLICABILE: state null, reason;
    - origin proposto_dalla_skill: solo mancante/MANCANTE senza reference; citato_dall_utente MANCANTE: reference.
    Restituisce lo stato del documento.
    """
    if d.get("source") not in ("documento", "dichiarazione"):
        errors.append(f"{tag}.source: uno tra documento, dichiarazione")
    status, state = d.get("status"), d.get("state")
    if status not in STATUSES:
        errors.append(f"{tag}.status: {status!r} fuori dal vocabolario comune ({', '.join(STATUSES)})")
    if not isinstance(d.get("examined"), bool):
        errors.append(f"{tag}.examined: true o false")
    if not text_or_null(d.get("ref")) or not text_or_null(d.get("reference")):
        errors.append(f"{tag}: ref e reference testo oppure null")
    first, dated = check_date(d, tag, errors, as_of)
    has_note = check_date_note(d, tag, errors)
    origin = d.get("origin")
    if has_origin:
        if origin not in ("citato_dall_utente", "proposto_dalla_skill"):
            errors.append(f"{tag}.origin: citato_dall_utente oppure proposto_dalla_skill")
        elif origin == "proposto_dalla_skill":
            if status not in ("MANCANTE", "NON_APPLICABILE") or state not in ("mancante", None) or d.get("examined") is not False:
                errors.append(f"{tag}: un documento non citato dall'utente (proposto_dalla_skill) è solo da richiedere: "
                              "state mancante, status MANCANTE, mai ricevuto, esaminato o dichiarato")
            if d.get("reference") is not None:
                errors.append(f"{tag}.reference: null per un documento proposto dalla skill (l'utente non l'ha citato)")
        elif status == "MANCANTE" and not text(d.get("reference")):
            errors.append(f"{tag}.reference: un documento citato dall'utente e MANCANTE richiede il riferimento al messaggio "
                          "in cui lo cita (altrimenti è proposto_dalla_skill)")
    if status == "NON_APPLICABILE":
        if state is not None or d.get("examined") is True or not text(d.get("reason")):
            errors.append(f"{tag}: NON_APPLICABILE richiede state null, examined false e reason")
        return status
    check_attenuated(d, tag, errors)
    if state not in ("ricevuto", "esaminato", "mancante"):
        errors.append(f"{tag}.state: uno tra esaminato, ricevuto, mancante (null solo con NON_APPLICABILE)")
        return status
    if state == "esaminato":
        if d.get("source") != "documento" or d.get("examined") is not True or not text(d.get("ref")):
            errors.append(f"{tag}: esaminato richiede source documento, examined true e ref (contenuto in sessione, letto)")
        if dated and as_of is not None and first > as_of:
            if status != "DA_CONFERMARE" or not has_note:
                errors.append(f"{tag}: documento datato {d.get('date')} dopo la data della scheda (as_of {as_of.isoformat()}): "
                              "VERIFICATO rifiutato; DA_CONFERMARE con date_note")
        elif dated:
            if status != "VERIFICATO":
                errors.append(f"{tag}: documento esaminato con data leggibile (anche parziale) è VERIFICATO")
        else:
            if status != "DICHIARATO" or not has_note:
                errors.append(f"{tag}: documento esaminato senza data: DICHIARATO con examined true e date_note (motivo o data "
                              "come scritta), mai VERIFICATO né «ricevuto, da confermare»")
        return status
    if d.get("examined") is True:
        errors.append(f"{tag}: examined true solo con state esaminato")
    if status == "VERIFICATO":
        errors.append(f"{tag}: VERIFICATO richiede un documento incollato, esaminato e datato (una dichiarazione in chat "
                      "o un documento citato e non fornito non bastano)")
    if state == "ricevuto":
        if d.get("source") != "documento" or not text(d.get("ref")):
            errors.append(f"{tag}: ricevuto richiede source documento e ref del file arrivato")
        if status != "DA_CONFERMARE":
            errors.append(f"{tag}: ricevuto ma non letto è DA_CONFERMARE")
    if state == "mancante":
        if d.get("ref") is not None:
            errors.append(f"{tag}: mancante non ha ref (null); il messaggio che lo cita va in reference")
        if status not in ("MANCANTE", "DICHIARATO", "NON_VERIFICABILE"):
            errors.append(f"{tag}: mancante è MANCANTE, DICHIARATO (citato o letto dall'utente, non fornito) o NON_VERIFICABILE")
        if status == "DICHIARATO" and not text(d.get("reference")):
            errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (messaggio e data)")
        if d.get("date") is not None and status != "DICHIARATO":
            errors.append(f"{tag}.date: per un documento non fornito solo la data dichiarata dall'utente (DICHIARATO), altrimenti null")
    return status


def examined(d):
    return isinstance(d, dict) and d.get("state") == "esaminato" and d.get("examined") is True


def verified(d):
    return examined(d) and d.get("status") == "VERIFICATO"


def check_attenuated(obj, tag, errors, field="reference"):
    """Un dato detto in forma attenuata («a memoria», «circa», «che io sappia») è DA_CONFERMARE, mai DICHIARATO."""
    ref = obj.get(field)
    if obj.get("status") in ("DICHIARATO", "VERIFICATO") and isinstance(ref, str):
        m = ATTENUATED_RE.search(ref)
        if m:
            errors.append(f"{tag}: dato detto in forma attenuata ({m.group(0)!r} nel riferimento): DA_CONFERMARE, "
                          "mai DICHIARATO né VERIFICATO")


# ---------------------------------------------------------------- dati che non si deducono
def check_context_refs(ctx, fields, errors, doc_ids=()):
    """context.refs.<campo>: citazione letterale «…» delle parole dell'utente o del documento che contiene il valore,
    oppure l'id di un documento esaminato (doc_ids). Per i campi in `fields` un valore senza riferimento è dedotto:
    null (MANCANTE) e domanda. Restituisce i campi non null senza riferimento valido."""
    refs = ctx.get("refs")
    if refs is None:
        refs = {}
    elif not isinstance(refs, dict):
        errors.append("context.refs: oggetto {campo: «citazione» o id del documento esaminato}")
        refs = {}
    for k in refs:
        if k not in fields:
            errors.append(f"context.refs.{k}: campo non previsto; ammessi: {', '.join(fields)}")
    bad = []
    for f in fields:
        val = ctx.get(f)
        if val is None:
            continue
        ref = refs.get(f)
        if isinstance(ref, str) and ref in doc_ids:
            continue
        if not quoted(ref):
            errors.append(f"context.{f}: {val!r} senza riferimento: context.refs.{f} con la citazione «…» delle parole "
                          "dell'utente o l'id di un documento esaminato; mai dedotto (altrimenti null e domanda)")
            bad.append(f)
        elif isinstance(val, str) and not any(val.lower() in q.lower() for q in QUOTE_RE.findall(ref)):
            errors.append(f"context.{f}: {val!r} non compare nella citazione {ref!r}: si riportano le parole dell'utente "
                          "o del documento, mai un valore dedotto (per esempio la giurisdizione da una città o il settore "
                          "dal nome della società)")
            bad.append(f)
    return bad


def check_context_text(ctx, fields, errors):
    """Campi di contesto: parole dell'utente o del documento, oppure null; mai una frase che dichiari il dato ignoto."""
    for f in fields:
        v = ctx.get(f)
        if not text_or_null(v):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
        elif isinstance(v, str) and UNKNOWN_RE.search(v):
            errors.append(f"context.{f}: {v!r} descrive un dato ignoto: il dato ignoto è null (motivo nelle lacune)")


def check_counterparty(ctx, errors):
    """context.counterparty: soggetto (investitore, fondo) a cui ci si rivolge, con le parole dell'utente, oppure null."""
    cp = ctx.get("counterparty")
    if cp is None:
        return None
    if not isinstance(cp, dict) or not text(cp.get("name")) or not text(cp.get("reference")):
        errors.append("context.counterparty: null oppure {name, reference} con il nome come scritto dall'utente e il messaggio")
        return None
    return cp["name"]


# ---------------------------------------------------------------- esiti
def check_outcome(doc, errors, has_result, data_missing, source_issue, gaps):
    """Confine unico fra gli esiti (sezione «Esiti» del contratto e di ogni SKILL.md).

    has_result: la skill ha prodotto almeno un risultato (definito da ciascun validatore);
    data_missing: mancano dati che l'utente può dare in chat (precedenza: BLOCCATO_DA_DATI);
    source_issue: senza risultati, l'unico ostacolo sono le fonti (dato essenziale in CONFLITTO_FONTI nel suo insieme,
                  fonte necessaria citata e non fornita);
    gaps: lacune aperte (testi brevi) che impediscono COMPLETO.
    Restituisce l'esito atteso.
    """
    outcome = doc.get("outcome")
    if has_result:
        expected = "PARZIALE" if gaps else "COMPLETO"
    elif data_missing or not source_issue:
        expected = "BLOCCATO_DA_DATI"
    else:
        expected = "BLOCCATO_DA_FONTI"
    if outcome not in OUTCOMES:
        errors.append(f"outcome: {outcome!r} non ammesso; esiti ammessi: {', '.join(OUTCOMES)} (atteso {expected})")
        return expected
    if outcome != "COMPLETO" and not text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    if outcome != "COMPLETO" and not text_list(doc.get("gaps")):
        errors.append("gaps: lacune e verifiche richieste per un esito non COMPLETO")
    if outcome == expected:
        return expected
    if outcome == "COMPLETO" and has_result:
        shown = "; ".join(gaps[:6]) + (f"; e altre {len(gaps) - 6}" if len(gaps) > 6 else "")
        errors.append(f"outcome COMPLETO incompatibile con lacune aperte: {shown}; l'esito è PARZIALE")
    elif outcome in BLOCKED and has_result:
        errors.append(f"outcome {outcome}: c'è almeno un risultato della skill, l'esito è {expected}")
    elif outcome in ("PARZIALE", "COMPLETO"):
        errors.append(f"outcome {outcome}: nessun risultato della skill; l'esito è {expected}")
    elif expected == "BLOCCATO_DA_DATI":
        errors.append("outcome BLOCCATO_DA_FONTI: mancano dati che l'utente può dare in chat (precedenza di "
                      "BLOCCATO_DA_DATI); il documento mancante va nel motivo e nelle domande")
    else:
        errors.append("outcome BLOCCATO_DA_DATI: i dati ci sono e l'unico ostacolo sono le fonti (conflitto su un dato "
                      "essenziale o fonte necessaria citata e non fornita): BLOCCATO_DA_FONTI")
    return expected


# ---------------------------------------------------------------- id citati nei testi liberi
def check_cited_ids(doc, known, id_re, errors):
    texts = [doc.get("outcome_reason")]
    for key in ("gaps", "pending_decisions", "questions"):
        v = doc.get(key)
        if isinstance(v, list):
            texts += v
    for t in texts:
        for ref_id in id_re.findall(t if isinstance(t, str) else ""):
            if ref_id not in known:
                errors.append(f"{ref_id}: citato in outcome_reason, gaps, pending_decisions o questions ma non presente nella scheda")


def check_pending(doc, errors):
    pd = doc.get("pending_decisions")
    if not isinstance(pd, list):
        errors.append("pending_decisions: elenco richiesto (anche vuoto)")
        return
    for n, x in enumerate(pd):
        if not text(x):
            errors.append(f"pending_decisions[{n}]: testo richiesto")


def main_for(validate, usage):
    def main(argv=None):
        argv = sys.argv if argv is None else argv
        if len(argv) != 2:
            print(f"uso: {usage}", file=sys.stderr)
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
    return main
