#!/usr/bin/env python3
"""Valida una scheda di simulazione cap table e ne ricalcola gli scenari.

Controlla forma, coerenza e aritmetica; non valuta la società né l'opportunità del round.
Regole: campi non forniti = null (mai segnaposto né 0); senza valutazione, importi o numero di azioni
non si calcola (esito BLOCCATO_DA_DATI); VERIFICATO solo con documento esaminato e datato, altrimenti
DICHIARATO con riferimento; gli scenari sono IPOTESI, mai previsioni; COMPLETO incompatibile con
perimetro ignoto; le quote sommano al 100% con tolleranza; i risultati sono ricalcolati e confrontati.
Con strumenti fuori modello presenti lo scenario è NON_APPLICABILE: esito PARZIALE se i dati di base ci sono,
BLOCCATO_DA_DATI se mancano. Con quote solo percentuali (azioni non note) e pool noto (0 dichiarato o %) si
calcolano le sole quote percentuali post-round (IPOTESI, nessun prezzo per azione né numero di azioni).
"""
import json
import math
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
DOC_KINDS = {"statuto", "term_sheet", "libro_soci", "visura", "patti_parasociali", "dichiarazione"}
VERIFYING_KINDS = {"statuto", "term_sheet", "libro_soci", "visura", "patti_parasociali"}
PERIMETER_KEYS = ("safe", "convertibili", "preferenze", "secondari", "diritti_speciali")
PERIMETER_VALUES = {"presenti", "assenti", "non_noto"}
UNKNOWN_STATUSES = {"MANCANTE", "NON_VERIFICABILE", "DA_CONFERMARE"}
SCENARIO_STATUSES = {"IPOTESI", "MANCANTE", "NON_APPLICABILE"}
FORBIDDEN_KEYS = {
    "valutazione_congrua", "offerta_equa", "garanzia", "consulenza_di_investimento",
    "previsione", "forecast", "probabilita", "probability", "raccomandazione",
}
VERDICT_RE = re.compile(r"\b(valutazione|offerta|prezzo)\s+(è\s+|e'\s+)?(congru\w*|equ[ao]\b|giust[ao]\b|alt[ao]\b|bass[ao]\b|corrett[ao]\b)"
                        r"|\b(conviene|consiglio\s+di\s+(accettare|rilanciare)|dovete\s+rilanciare|varr[àa]\b)", re.IGNORECASE)
PLACEHOLDERS = {"n/a", "na", "n.d.", "nd", "tbd", "todo", "xxx", "???", "-", "--", "?", "da definire", "non disponibile"}
SH_RE = re.compile(r"^SH-\d{2,}$")
DOC_RE = re.compile(r"^DOC-\d{2,}$")
SCN_RE = re.compile(r"^SCN-\d{2,}$")
SCENARIO_KINDS = {"cap_table", "solo_quota_investitore"}
CONFLICTS = []   # fatti in CONFLITTO_FONTI raccolti durante una validazione
TOL_FRACTION = 1e-6   # quote (frazioni)
TOL_SUM = 1e-5        # somma delle quote
TOL_SHARES = 1e-6     # azioni intere: regola di arrotondamento del motore, nessuna tolleranza
TOL_MONEY = 0.01
TOL_PRICE = 1e-4


# ---------------------------------------------------------------- motore unico (scripts/dilution.py)
from dilution import compute, compute_pct, investor_only  # noqa: E402,F401


# ---------------------------------------------------------------- utilità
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


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _int_pos(v):
    return isinstance(v, int) and not isinstance(v, bool) and v > 0


def _close(a, b, tol):
    return _num(a) and _num(b) and abs(a - b) <= tol + 1e-9 * abs(b)


def _claim(tag, obj, key, docs, errors, value_ok, value_msg, alt=None):
    """Controlla un'affermazione sui fatti: valore o null, stato, riferimento, documenti.

    alt: chiave alternativa (es. pct) con cui il fatto può essere noto anche con `key` null:
    in tal caso lo stato descrive il dato alternativo (DICHIARATO con riferimento, mai MANCANTE).
    """
    value = obj.get(key)
    status = obj.get("status")
    C.check_attenuated(obj, tag, errors)
    if status not in STATUSES:
        errors.append(f"{tag}.status: uno tra {sorted(STATUSES)}")
        return value, False
    if value is None:
        if status == "CONFLITTO_FONTI":
            ids = obj.get("document_ids")
            ex = [x for x in ids or [] if isinstance(x, str) and x in docs and docs[x].get("examined") is True] \
                if isinstance(ids, list) else []
            if len(set(ex)) < 2:
                errors.append(f"{tag}: CONFLITTO_FONTI richiede almeno due documenti esaminati distinti in document_ids "
                              f"e {key} null (non si sceglie una versione)")
            if obj.get(alt) is not None if alt else False:
                errors.append(f"{tag}.{alt}: null con CONFLITTO_FONTI")
            CONFLICTS.append(tag)
            return None, False
        if alt is not None and obj.get(alt) is not None:
            if status in ("MANCANTE", "NON_APPLICABILE"):
                errors.append(f"{tag}.status: {status} incompatibile con {alt} valorizzato (quota nota ma {key} null: usare DICHIARATO con riferimento, o VERIFICATO con documento)")
            else:
                _support(tag, obj, status, docs, errors)
            return None, False
        if status not in UNKNOWN_STATUSES | {"NON_APPLICABILE"}:
            errors.append(f"{tag}.{key}: null ammesso solo con stato tra {sorted(UNKNOWN_STATUSES | {'NON_APPLICABILE'})}")
        return None, False
    if not value_ok(value):
        errors.append(f"{tag}.{key}: {value_msg}")
        return None, False
    if status in ("MANCANTE", "NON_APPLICABILE"):
        errors.append(f"{tag}.status: {status} incompatibile con un valore presente")
    _support(tag, obj, status, docs, errors)
    return value, True


def _support(tag, obj, status, docs, errors, kinds=VERIFYING_KINDS):
    """Documenti e riferimento a sostegno dello stato."""
    ids = obj.get("document_ids")
    if ids is not None and (not isinstance(ids, list) or not all(isinstance(x, str) and x in docs for x in ids)):
        errors.append(f"{tag}.document_ids: elenco di id presenti in documents oppure null")
        ids = None
    verifying = [docs[x] for x in ids or [] if _doc_verifies(docs[x], kinds)]
    if status == "VERIFICATO" and not verifying:
        errors.append(f"{tag}: VERIFICATO richiede un documento ({sorted(kinds)}) incollato, esaminato e con data leggibile "
                      "non successiva ad as_of; altrimenti DICHIARATO con riferimento")
    if status == "DICHIARATO" and not _text(obj.get("reference")):
        errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (chi lo ha dichiarato, dove, quando)")


def _doc_verifies(d, kinds=VERIFYING_KINDS):
    """Documento societario incollato, esaminato e con data leggibile (anche parziale), non successiva ad as_of."""
    return d.get("kind") in kinds and d.get("examined") is True and d.get("_dated_ok") is True


# ---------------------------------------------------------------- validazione
def validate(doc):
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    if C.is_refusal_only(doc):
        return C.validate_refusal_only(doc)
    errors = []
    del CONFLICTS[:]
    C.scan(doc, errors, FORBIDDEN_KEYS, VERDICT_RE,
           "nessuna valutazione di congruità, offerta equa, garanzia, previsione o consulenza di investimento")
    C.check_refused(doc, errors)
    C.check_questions(doc, errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    C.check_context_text(ctx, ("company", "currency", "legal_form"), errors)
    unit = ctx.get("capital_unit")
    if unit not in (None, "azioni", "quote"):
        errors.append("context.capital_unit: azioni, quote oppure null")
    lf = ctx.get("legal_form")
    if isinstance(lf, str):
        lfn = re.sub(r"[\s.]", "", lf.lower())
        if ("srl" in lfn or "responsabilitàlimitata" in lfn) and unit == "azioni":
            errors.append("context.capital_unit: una S.r.l. ha quote, non azioni (shares = unità di quota nominale, prezzo per unità)")
        if ("spa" in lfn or "perazioni" in lfn) and unit == "quote":
            errors.append("context.capital_unit: una S.p.A. ha azioni, non quote")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")
    as_of_d = C.as_of_date(ctx)

    outcome = doc.get("outcome")

    # documenti
    docs = {}
    dl = doc.get("documents")
    if not isinstance(dl, list):
        errors.append("documents: elenco richiesto (anche vuoto)")
        dl = []
    for n, d in enumerate(dl):
        if not isinstance(d, dict) or not isinstance(d.get("id"), str) or not DOC_RE.match(d["id"]):
            errors.append(f"documents[{n}]: oggetto con id nel formato DOC-nn")
            continue
        if d["id"] in docs:
            errors.append(f"{d['id']}: id duplicato")
        d = docs[d["id"]] = dict(d)   # copia: il validatore non modifica la scheda
        if not _text(d.get("ref")) or d.get("kind") not in DOC_KINDS:
            errors.append(f"{d['id']}: ref e kind tra {sorted(DOC_KINDS)} richiesti")
        first, dated = C.check_date(d, d["id"], errors)
        has_note = C.check_date_note(d, d["id"], errors)
        if not isinstance(d.get("examined"), bool):
            errors.append(f"{d['id']}.examined: true o false")
        elif d["examined"] and d.get("kind") != "dichiarazione" and not dated and not has_note:
            errors.append(f"{d['id']}: documento esaminato senza data: date_note richiesto (data come scritta o motivo); "
                          "non verifica nulla (i dati restano DICHIARATO)")
        # data successiva ad as_of: si registra come scritta, ma il documento non rende VERIFICATO alcun dato
        d["_dated_ok"] = bool(dated and not (as_of_d and first > as_of_d))
        if d.get("kind") == "dichiarazione" and d.get("examined") is True:
            errors.append(f"{d['id']}: una dichiarazione in chat non è un documento esaminato (examined false)")

    # forma societaria mai dedotta (tema 8): dalle parole dell'utente o da un documento esaminato
    C.check_context_refs(ctx, ("legal_form",), errors, {i for i, d in docs.items() if d.get("examined") is True})

    # soci
    shares, holders_ok = {}, True
    hl = doc.get("shareholders")
    if not isinstance(hl, list):
        errors.append("shareholders: elenco richiesto (anche vuoto se non noto)")
        hl = []
    seen = set()
    declared_pct = {}
    pct_pool0, pct_total = None, None
    for n, h in enumerate(hl):
        hid = h.get("id") if isinstance(h, dict) else None
        tag = hid if isinstance(hid, str) else f"shareholders[{n}]"
        if not isinstance(h, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            holders_ok = False
            continue
        if not isinstance(hid, str) or not SH_RE.match(hid):
            errors.append(f"{tag}: id nel formato SH-nn")
        elif hid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(hid)
        if not _text(h.get("name")):
            errors.append(f"{tag}.name: richiesto")
        val, ok = _claim(tag, h, "shares", docs, errors, _int_pos, "numero intero di azioni > 0 oppure null se non noto (mai 0)", alt="pct")
        if ok:
            shares[hid] = val
        else:
            holders_ok = False
        dp = h.get("declared_post_pct")
        if dp is not None and (not _num(dp) or not 0 < dp <= 1):
            errors.append(f"{tag}.declared_post_pct: frazione in (0, 1] (quota post-round come dichiarata dall'utente, non calcolata) oppure null")
        p = h.get("pct")
        if p is not None:
            if not _num(p) or not 0 < p <= 1:
                errors.append(f"{tag}.pct: frazione in (0, 1] oppure null")
            else:
                declared_pct[hid] = p
    if not hl:
        holders_ok = False

    pool = doc.get("option_pool")
    pool_shares, pool_ok, pool_pct = None, False, None
    if not isinstance(pool, dict):
        errors.append("option_pool: oggetto richiesto (shares null se non noto)")
    else:
        pool_shares, pool_ok = _claim("option_pool", pool, "shares", docs, errors,
                                      lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0,
                                      "numero intero di azioni >= 0 dichiarato oppure null se non noto", alt="pct")
        pp = pool.get("pct")
        if pp is not None and pool_shares == 0:
            errors.append("option_pool.pct: con pool zero dichiarato (shares 0) pct resta null")
        elif pp is not None:
            if not _num(pp) or not 0 < pp < 1:
                errors.append("option_pool.pct: frazione in (0, 1) oppure null (pool 0 = shares 0 dichiarato, non pct)")
            else:
                pool_pct = pp

    # quote dichiarate: coerenti con le azioni e somma 100%
    pct_incoherent = False
    if holders_ok and pool_ok and declared_pct:
        tot = sum(shares.values()) + pool_shares
        for hid, p in declared_pct.items():
            if not _close(p, shares[hid] / tot, TOL_FRACTION):
                errors.append(f"{hid}.pct: non coerente con le azioni (atteso {shares[hid] / tot:.6f})")
        if len(declared_pct) == len(shares) and not _close(sum(declared_pct.values()) + pool_shares / tot, 1, TOL_SUM):
            errors.append("shareholders.pct: le quote (pool incluso) devono sommare al 100%")
        if pool_pct is not None and not _close(pool_pct, pool_shares / tot, TOL_FRACTION):
            errors.append(f"option_pool.pct: non coerente con le azioni (atteso {pool_shares / tot:.6f})")
    elif hl and len(declared_pct) == len(hl):
        # quote solo percentuali (azioni non note): soci + pool dichiarato devono fare 100%
        total_pct = sum(declared_pct.values()) + (pool_pct or 0.0)
        if not _close(total_pct, 1, TOL_SUM):
            pct_incoherent = True
            pct_total = total_pct
        elif all(isinstance(h, dict) and h.get("shares") is None for h in hl):
            # calcolo delle sole quote percentuali: pool noto (0 dichiarato oppure pct)
            if pool_ok and pool_shares == 0:
                pct_pool0 = 0.0
            elif isinstance(pool, dict) and pool_shares is None and pool_pct is not None \
                    and pool.get("status") not in ("MANCANTE", "NON_APPLICABILE"):
                pct_pool0 = pool_pct

    # perimetro
    per = doc.get("perimeter")
    per_present, per_unknown = False, False
    if not isinstance(per, dict):
        errors.append(f"perimeter: oggetto richiesto con le voci {list(PERIMETER_KEYS)}")
        per_unknown = True
    else:
        for k in PERIMETER_KEYS:
            item = per.get(k)
            tag = f"perimeter.{k}"
            if not isinstance(item, dict) or item.get("value") not in PERIMETER_VALUES:
                errors.append(f"{tag}.value: uno tra {sorted(PERIMETER_VALUES)}")
                per_unknown = True
                continue
            if item["value"] == "non_noto":
                per_unknown = True
                if item.get("status") not in UNKNOWN_STATUSES:
                    errors.append(f"{tag}.status: con valore non_noto uno tra {sorted(UNKNOWN_STATUSES)}")
            else:
                _claim(tag, item, "value", docs, errors, lambda v: True, "")
                if item["value"] == "presenti":
                    per_present = True
            det = item.get("details")
            if det is not None:
                if item["value"] != "presenti" or not isinstance(det, dict):
                    errors.append(f"{tag}.details: solo con value presenti, oggetto {{amount, currency, date, date_text}} oppure null")
                else:
                    am = det.get("amount")
                    if am is not None and (not _num(am) or am <= 0):
                        errors.append(f"{tag}.details.amount: importo positivo come dichiarato oppure null")
                    if not _text_or_null(det.get("currency")) or not _text_or_null(det.get("date_text")):
                        errors.append(f"{tag}.details: currency e date_text testo oppure null")
                    if det.get("date") is not None and C.bounds(det["date"]) is None:
                        errors.append(f"{tag}.details.date: YYYY-MM-DD, YYYY-MM, YYYY oppure null (data relativa in date_text)")

    # scenari
    sl = doc.get("scenarios")
    if not isinstance(sl, list):
        errors.append("scenarios: elenco richiesto (anche vuoto)")
        sl = []
    n_computed = n_data_blocked = n_na = n_pct_computed = n_producible = n_investor_only = 0
    na_base_ok = False
    seen = set()
    for n, s in enumerate(sl):
        sid = s.get("id") if isinstance(s, dict) else None
        tag = sid if isinstance(sid, str) else f"scenarios[{n}]"
        if not isinstance(s, dict):
            errors.append(f"{tag}: deve essere un oggetto")
            continue
        if not isinstance(sid, str) or not SCN_RE.match(sid):
            errors.append(f"{tag}: id nel formato SCN-nn")
        elif sid in seen:
            errors.append(f"{tag}: id duplicato")
        seen.add(sid)
        if not _text(s.get("label")):
            errors.append(f"{tag}.label: richiesto")
        if not _text_or_null(s.get("round_date_text")):
            errors.append(f"{tag}.round_date_text: data del round come detta dall'utente (testo) oppure null")
        v, i, pt = s.get("pre_money"), s.get("investment"), s.get("pool_target_post_pct")
        for f, val in (("pre_money", v), ("investment", i)):
            if val is not None and (not _num(val) or val <= 0):
                errors.append(f"{tag}.{f}: numero positivo oppure null se non fornito (mai 0)")
        if pt is not None and (not _num(pt) or not 0 < pt < 1):
            errors.append(f"{tag}.pool_target_post_pct: frazione tra 0 e 1 (esclusi) oppure null (nessun top-up); 0.1 = 10% del capitale post-round, non 10")
        terms = s.get("terms")
        if terms is not None:
            if not isinstance(terms, dict) or terms.get("status") not in STATUSES:
                errors.append(f"{tag}.terms: oggetto con status del vocabolario, document_ids e reference oppure null")
            elif terms["status"] in ("MANCANTE", "NON_APPLICABILE"):
                errors.append(f"{tag}.terms.status: {terms['status']} incompatibile con termini del round forniti")
            else:
                _support(f"{tag}.terms", terms, terms["status"], docs, errors, kinds={"term_sheet"})
                C.check_attenuated(terms, f"{tag}.terms", errors)
        status, result = s.get("status"), s.get("result")
        if status not in SCENARIO_STATUSES:
            errors.append(f"{tag}.status: uno tra {sorted(SCENARIO_STATUSES)} (gli scenari sono ipotesi, non decisioni né previsioni)")
            continue
        vi_ok = _num(v) and v > 0 and _num(i) and i > 0
        data_ok = holders_ok and pool_ok and not pct_incoherent and vi_ok
        pct_ok = pct_pool0 is not None and vi_ok
        if per_present:
            n_na += 1
            na_base_ok = na_base_ok or data_ok or pct_ok
            if status != "NON_APPLICABILE" or result is not None:
                errors.append(f"{tag}: con strumenti fuori modello presenti (SAFE, convertibili, preferenze, secondari, diritti speciali) stato NON_APPLICABILE e result null")
            continue
        kind = s.get("kind", "cap_table")
        if kind not in SCENARIO_KINDS:
            errors.append(f"{tag}.kind: uno tra {sorted(SCENARIO_KINDS)} (assente = cap_table)")
            continue
        if kind == "solo_quota_investitore":
            # pre-money e importo noti, cap table non fornita: solo post-money e quota del nuovo investitore dal motore
            if hl:
                errors.append(f"{tag}.kind: solo_quota_investitore solo senza soci in scheda (con i soci si simula la cap table)")
                continue
            if pt is not None:
                errors.append(f"{tag}.pool_target_post_pct: null in solo_quota_investitore (il pool richiede la cap table)")
            if not vi_ok:
                n_data_blocked += 1
                if result is not None or status != "MANCANTE":
                    errors.append(f"{tag}: senza pre-money e importo status MANCANTE e result null")
                continue
            n_producible += 1
            if outcome in C.BLOCKED and result is None:
                continue
            if status != "IPOTESI":
                errors.append(f"{tag}.status: IPOTESI per uno scenario calcolato")
            if not isinstance(result, dict):
                errors.append(f"{tag}.result: richiesto (pre-money e importo noti), ricalcolato dal validatore")
                continue
            n_computed += 1
            n_investor_only += 1
            _check_result(tag, result, investor_only(v, i), errors)
            continue
        if not (data_ok or pct_ok):
            n_data_blocked += 1
            if result is not None:
                errors.append(f"{tag}.result: senza valutazione, importi e numero di azioni non si calcola (result null)")
            if status != "MANCANTE":
                errors.append(f"{tag}.status: MANCANTE quando mancano dati per il calcolo")
            continue
        n_producible += 1
        if outcome in C.BLOCKED and result is None:
            continue   # l'esito bloccato è segnalato dalla regola degli esiti: c'è un risultato producibile
        if status != "IPOTESI":
            errors.append(f"{tag}.status: IPOTESI per uno scenario calcolato")
        try:
            if pct_ok:
                exp = compute_pct(declared_pct, pct_pool0, v, i, pt)
            else:
                exp = compute(shares, pool_shares, v, i, pt)
        except ValueError as exc:
            errors.append(f"{tag}: scenario non calcolabile ({exc})")
            continue
        if not isinstance(result, dict):
            errors.append(f"{tag}.result: richiesto (dati completi), ricalcolato dal validatore")
            continue
        n_computed += 1
        if pct_ok:
            n_pct_computed += 1
        _check_result(tag, result, exp, errors)

    if n_na and not na_base_ok:
        n_data_blocked += 1   # strumenti fuori modello e dati di base mancanti: BLOCCATO_DA_DATI, non PARZIALE

    if pct_incoherent:
        gl = doc.get("gaps")
        if not (isinstance(gl, list) and any(isinstance(g, str) and re.search(r"somm|quot|percent|%", g, re.I) for g in gl)):
            errors.append(f"gaps: dichiarare la lacuna sulle quote percentuali che sommano {pct_total:.1%} e non 100% (nessun calcolo, nessuna normalizzazione)")

    _check_free_figures(doc, hl, pool, sl, pct_total, errors)

    # esito (regola unica del contratto, sezione «Esiti»): risultato = scenario calcolato dal motore, oppure risposta
    # «fuori modello» (scenari NON_APPLICABILE) su dati di base noti
    has_result = n_producible > 0 or (n_na > 0 and na_base_ok)
    data_missing = n_data_blocked > 0 or not sl
    source_issue = bool(CONFLICTS)
    if CONFLICTS and not has_result:
        # i dati di base mancano solo perché in conflitto tra documenti esaminati: BLOCCATO_DA_FONTI
        others_missing = any(isinstance(h, dict) and h.get("shares") is None and h.get("pct") is None
                             and h.get("status") != "CONFLITTO_FONTI" for h in hl) or not hl \
            or (isinstance(pool, dict) and pool.get("shares") is None and pool.get("pct") is None
                and pool.get("status") != "CONFLITTO_FONTI") \
            or not any(isinstance(s, dict) and _num(s.get("pre_money")) and _num(s.get("investment")) for s in sl)
        data_missing = others_missing
    gaps = []
    if n_pct_computed:
        gaps.append("quote solo percentuali (numero di azioni non noto)")
    if n_investor_only:
        gaps.append("cap table non fornita (solo quota del nuovo investitore)")
    if per_unknown:
        gaps.append("perimetro non noto (SAFE, convertibili, preferenze, secondari, diritti speciali)")
    if per_present:
        gaps.append("strumenti fuori modello presenti (scenari NON_APPLICABILE)")
    if n_data_blocked or not n_computed:
        gaps.append("scenari non calcolati")
    if ctx.get("currency") is None:
        gaps.append("valuta non fornita")
    if pct_incoherent:
        gaps.append("quote percentuali che non sommano al 100%")
    facts = [(h.get("id"), h.get("status")) for h in hl if isinstance(h, dict)]
    facts.append(("option_pool", pool.get("status") if isinstance(pool, dict) else None))
    if isinstance(per, dict):
        facts += [(f"perimeter.{k}", per[k].get("status")) for k in PERIMETER_KEYS if isinstance(per.get(k), dict)]
    for name, st in facts:
        if st not in ("VERIFICATO", "NON_APPLICABILE"):
            gaps.append(f"{name} {st} (fatto: serve un documento esaminato e datato)")
    for s in sl:
        if isinstance(s, dict) and s.get("status") == "IPOTESI" and s.get("result") is not None:
            t = s.get("terms")
            st = t.get("status") if isinstance(t, dict) else None
            if st not in ("VERIFICATO", "DICHIARATO"):
                gaps.append(f"{s.get('id')}.terms {st} (termini del round dichiarati con riferimento o da term sheet esaminato)")
    for t in CONFLICTS:
        gaps.append(f"{t} CONFLITTO_FONTI")
    C.check_outcome(doc, errors, has_result, data_missing, source_issue, gaps)
    return errors


PCT_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s?%")
USER_TEXT_KEYS = {"reference", "ref", "date_note", "name"}   # parole dell'utente o dei documenti


def _pcts_in(o, mode, under_user=False):
    """Percentuali nei testi. mode "free": testi liberi della scheda (esclusi result, refused_requests e le parole
    dell'utente); mode "user": solo le parole dell'utente o dei documenti (reference, ref, date_note, name)."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k in ("result", "refused_requests"):
                continue
            user = under_user or k in USER_TEXT_KEYS
            if mode == "free" and user:
                continue
            yield from _pcts_in(v, mode, user)
    elif isinstance(o, list):
        for v in o:
            yield from _pcts_in(v, mode, under_user)
    elif isinstance(o, str) and (mode == "free" or under_user):
        for m in PCT_RE.findall(o):
            yield float(m.replace(",", "."))


def _check_free_figures(doc, hl, pool, sl, pct_total, errors):
    """Nessuna cifra calcolata fuori da result: le percentuali nei testi liberi (label, gaps, outcome_reason, note)
    sono solo dati in ingresso (quote dichiarate, pool, pool obiettivo), parole dell'utente nei reference, la somma
    delle quote dichiarate o 100%."""
    allowed = {100.0}
    for h in hl:
        if isinstance(h, dict):
            for f in ("pct", "declared_post_pct"):
                if _num(h.get(f)):
                    allowed.add(round(h[f] * 100, 4))
    if isinstance(pool, dict) and _num(pool.get("pct")):
        allowed.add(round(pool["pct"] * 100, 4))
    for sc in sl:
        if isinstance(sc, dict) and _num(sc.get("pool_target_post_pct")):
            allowed.add(round(sc["pool_target_post_pct"] * 100, 4))
    if pct_total is not None:
        allowed.add(round(pct_total * 100, 4))
    allowed.update(round(x, 4) for x in _pcts_in(doc, "user"))
    bad = sorted({x for x in _pcts_in(doc, "free") if not any(abs(x - a) < 0.05 for a in allowed)})
    if bad:
        errors.append("testi liberi: percentuali non presenti tra i dati in ingresso né in result "
                      f"({', '.join(f'{x:g}%' for x in bad)}): ogni cifra calcolata proviene da result (motore unico)")


def _check_result(tag, r, exp, errors):
    checks = (("post_money", TOL_MONEY), ("price_per_share", TOL_PRICE), ("new_investor_shares", TOL_SHARES),
              ("new_pool_shares", TOL_SHARES), ("post_total_shares", TOL_SHARES),
              ("new_investor_pct", TOL_FRACTION), ("pool_post_pct", TOL_FRACTION))
    rnd = r.get("rounding")
    if exp.get("rounding") is None:
        if rnd is not None:
            errors.append(f"{tag}.result.rounding: null senza numero di azioni (nessun arrotondamento)")
    elif not isinstance(rnd, dict) or rnd.get("rule") != "per_difetto" \
            or not _close(rnd.get("residual_amount"), exp["rounding"]["residual_amount"], TOL_MONEY):
        errors.append(f"{tag}.result.rounding: {{\"rule\": \"per_difetto\", \"residual_amount\": "
                      f"{exp['rounding']['residual_amount']:.2f}}} (azioni intere per difetto, residuo non investito in azioni)")
    for k, tol in checks:
        if exp[k] is None:
            if r.get(k) is not None:
                errors.append(f"{tag}.result.{k}: senza numero di azioni va null (nessun prezzo per azione né numero di azioni), trovato {r.get(k)!r}")
        elif not _close(r.get(k), exp[k], tol):
            errors.append(f"{tag}.result.{k}: ricalcolato {exp[k]!r}, trovato {r.get(k)!r}")
    own = r.get("ownership")
    if exp["ownership"] is None:
        if own is not None:
            errors.append(f"{tag}.result.ownership: null senza cap table (solo quota del nuovo investitore)")
        return
    if not isinstance(own, dict) or set(own) != set(exp["ownership"]):
        errors.append(f"{tag}.result.ownership: una quota per ciascun socio ({sorted(exp['ownership'])})")
        return
    for k, v in exp["ownership"].items():
        if not _close(own[k], v, TOL_FRACTION):
            errors.append(f"{tag}.result.ownership.{k}: ricalcolato {v:.6f}, trovato {own[k]!r}")
    total = sum(x for x in own.values() if _num(x)) + (r.get("pool_post_pct") if _num(r.get("pool_post_pct")) else 0) \
        + (r.get("new_investor_pct") if _num(r.get("new_investor_pct")) else 0)
    if not _close(total, 1, TOL_SUM):
        errors.append(f"{tag}.result: le quote (soci, pool, nuovo investitore) devono sommare al 100%, trovato {total:.6f}")


main = C.main_for(validate, "validate_cap_table.py <scheda.json>")


if __name__ == "__main__":
    sys.exit(main(sys.argv))
