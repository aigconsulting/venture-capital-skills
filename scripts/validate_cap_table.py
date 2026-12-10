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
import re
import sys
from datetime import date

STATUSES = {
    "VERIFICATO", "DICHIARATO", "DA_CONFERMARE", "NON_VERIFICABILE", "CONFLITTO_FONTI",
    "IPOTESI", "PROPOSTA", "DECISIONE_APPROVATA", "MANCANTE", "NON_APPLICABILE",
}
OUTCOMES = {"COMPLETO", "PARZIALE", "BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"}
DOC_KINDS = {"statuto", "term_sheet", "libro_soci", "visura", "patti_parasociali", "dichiarazione"}
VERIFYING_KINDS = {"statuto", "term_sheet", "libro_soci", "visura"}
PERIMETER_KEYS = ("safe", "convertibili", "preferenze", "secondari", "diritti_speciali")
PERIMETER_VALUES = {"presenti", "assenti", "non_noto"}
UNKNOWN_STATUSES = {"MANCANTE", "NON_VERIFICABILE", "DA_CONFERMARE"}
SCENARIO_STATUSES = {"IPOTESI", "MANCANTE", "NON_APPLICABILE"}
FORBIDDEN_KEYS = {
    "valutazione_congrua", "offerta_equa", "garanzia", "consulenza_di_investimento",
    "previsione", "forecast", "probabilita", "probability", "raccomandazione",
}
PLACEHOLDERS = {"n/a", "na", "n.d.", "nd", "tbd", "todo", "xxx", "???", "-", "--", "?", "da definire", "non disponibile"}
SH_RE = re.compile(r"^SH-\d{2,}$")
DOC_RE = re.compile(r"^DOC-\d{2,}$")
SCN_RE = re.compile(r"^SCN-\d{2,}$")
TOL_FRACTION = 1e-6   # quote (frazioni)
TOL_SUM = 1e-5        # somma delle quote
TOL_SHARES = 0.5      # azioni (ammesso arrotondamento all'intero)
TOL_MONEY = 0.01
TOL_PRICE = 1e-4


# ---------------------------------------------------------------- motore deterministico
def compute(shares, existing_pool, pre_money, investment, pool_target=None):
    """Round equity primario semplice con pool opzioni nel pre-money.

    shares: {id: azioni > 0}; existing_pool: azioni >= 0 (già presenti);
    pool_target: None (nessun top-up) oppure quota del pool sul post-round interamente diluito.
    Con pool_target il pool (esistente + nuovo) pesa solo sui soci preesistenti ("option pool shuffle").
    """
    def pos(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0
    if not pos(pre_money) or not pos(investment):
        raise ValueError("valutazione pre-money e investimento devono essere positivi e finiti")
    if not isinstance(shares, dict) or not shares or not all(pos(s) for s in shares.values()):
        raise ValueError("serve almeno un socio e ogni numero di azioni deve essere positivo")
    if not isinstance(existing_pool, (int, float)) or isinstance(existing_pool, bool) or not math.isfinite(existing_pool) or existing_pool < 0:
        raise ValueError("pool esistente: numero non negativo richiesto")
    e = math.fsum(shares.values())
    i = investment / (pre_money + investment)
    if pool_target is None:
        n = (e + existing_pool) / (1 - i)
        new_pool = 0.0
    else:
        if not isinstance(pool_target, (int, float)) or isinstance(pool_target, bool) or not 0 < pool_target < 1:
            raise ValueError("pool_target_post_pct deve essere tra 0 e 1 (esclusi) oppure null")
        if i + pool_target >= 1:
            raise ValueError("quota investitore e pool obiettivo non lasciano quota ai soci esistenti")
        n = e / (1 - i - pool_target)
        new_pool = pool_target * n - existing_pool
        if new_pool < -TOL_SHARES:
            raise ValueError("il pool esistente supera già l'obiettivo post-round")
        new_pool = max(new_pool, 0.0)
    inv_shares = i * n
    return {
        "post_money": pre_money + investment,
        "price_per_share": investment / inv_shares,
        "new_investor_shares": inv_shares,
        "new_pool_shares": new_pool,
        "post_total_shares": n,
        "new_investor_pct": i,
        "pool_post_pct": (existing_pool + new_pool) / n,
        "ownership": {k: s / n for k, s in shares.items()},
    }


def compute_pct(pcts, pool_pct, pre_money, investment, pool_target=None):
    """Quote percentuali post-round senza numero di azioni (nessun prezzo per azione).

    pcts: {id: frazione} dei soci sul capitale pre-round interamente diluito; pool_pct: frazione del pool
    esistente sullo stesso capitale (0.0 se pool zero dichiarato); le quote più il pool sommano a 1.
    Stesso modello di compute: pool obiettivo nel pre-money, pesa solo sui soci preesistenti.
    """
    def pos(x):
        return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0
    if not pos(pre_money) or not pos(investment):
        raise ValueError("valutazione pre-money e investimento devono essere positivi e finiti")
    if not isinstance(pcts, dict) or not pcts or not all(pos(x) and x <= 1 for x in pcts.values()):
        raise ValueError("serve almeno un socio e ogni quota deve essere in (0, 1]")
    if not isinstance(pool_pct, (int, float)) or isinstance(pool_pct, bool) or not 0 <= pool_pct < 1:
        raise ValueError("pool esistente: frazione in [0, 1) richiesta")
    a = math.fsum(pcts.values())
    if abs(a + pool_pct - 1) > TOL_SUM:
        raise ValueError(f"le quote (pool incluso) sommano {a + pool_pct:.4%} e non 100%")
    i = investment / (pre_money + investment)
    if pool_target is None:
        scale = (1 - i) / (a + pool_pct)
        own = {k: x * scale for k, x in pcts.items()}
        pool_post = pool_pct * scale
    else:
        if not isinstance(pool_target, (int, float)) or isinstance(pool_target, bool) or not 0 < pool_target < 1:
            raise ValueError("pool_target_post_pct deve essere tra 0 e 1 (esclusi) oppure null")
        if i + pool_target >= 1:
            raise ValueError("quota investitore e pool obiettivo non lasciano quota ai soci esistenti")
        holders = 1 - i - pool_target
        own = {k: x / a * holders for k, x in pcts.items()}
        existing_post = pool_pct / a * holders
        if existing_post > pool_target + TOL_FRACTION:
            raise ValueError("il pool esistente supera già l'obiettivo post-round")
        pool_post = pool_target
    return {
        "post_money": pre_money + investment,
        "price_per_share": None,
        "new_investor_shares": None,
        "new_pool_shares": None,
        "post_total_shares": None,
        "new_investor_pct": i,
        "pool_post_pct": pool_post,
        "ownership": own,
    }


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


def _walk(node, path, errors):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in FORBIDDEN_KEYS:
                errors.append(f"{path}.{k}: campo non ammesso (nessuna valutazione di congruità, offerta equa, garanzia, previsione o consulenza di investimento)")
            _walk(v, f"{path}.{k}", errors)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _walk(v, f"{path}[{i}]", errors)
    elif isinstance(node, float) and not math.isfinite(node):
        errors.append(f"{path}: numero non finito")


def _claim(tag, obj, key, docs, errors, value_ok, value_msg, alt=None):
    """Controlla un'affermazione sui fatti: valore o null, stato, riferimento, documenti.

    alt: chiave alternativa (es. pct) con cui il fatto può essere noto anche con `key` null:
    in tal caso lo stato descrive il dato alternativo (DICHIARATO con riferimento, mai MANCANTE).
    """
    value = obj.get(key)
    status = obj.get("status")
    if status not in STATUSES:
        errors.append(f"{tag}.status: uno tra {sorted(STATUSES)}")
        return value, False
    if value is None:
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
        errors.append(f"{tag}: VERIFICATO richiede un documento ({sorted(kinds)}) esaminato e datato; altrimenti DICHIARATO con riferimento")
    if status == "DICHIARATO" and not _text(obj.get("reference")):
        errors.append(f"{tag}.reference: DICHIARATO richiede un riferimento (chi lo ha dichiarato, dove, quando)")


def _doc_verifies(d, kinds=VERIFYING_KINDS):
    return d.get("kind") in kinds and d.get("examined") is True and _full_date(d.get("date"))


# ---------------------------------------------------------------- validazione
def validate(doc):
    errors = []
    if not isinstance(doc, dict):
        return ["radice: deve essere un oggetto"]
    _walk(doc, "$", errors)

    ctx = doc.get("context")
    if not isinstance(ctx, dict):
        errors.append("context: mancante")
        ctx = {}
    for f in ("company", "currency"):
        if not _text_or_null(ctx.get(f)):
            errors.append(f"context.{f}: testo oppure null se non fornito (non un segnaposto)")
    if not _full_date(ctx.get("as_of")):
        errors.append("context.as_of: data ISO richiesta")

    outcome = doc.get("outcome")
    if outcome not in OUTCOMES:
        errors.append(f"outcome: uno tra {sorted(OUTCOMES)}")
    elif outcome != "COMPLETO" and not _text(doc.get("outcome_reason")):
        errors.append("outcome_reason: motivo richiesto per un esito non COMPLETO")
    if outcome != "COMPLETO":
        gaps = doc.get("gaps")
        if not isinstance(gaps, list) or not gaps or not all(_text(g) for g in gaps):
            errors.append("gaps: lacune e verifiche richieste per un esito non COMPLETO")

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
        docs[d["id"]] = d
        if not _text(d.get("ref")) or d.get("kind") not in DOC_KINDS:
            errors.append(f"{d['id']}: ref e kind tra {sorted(DOC_KINDS)} richiesti")
        if d.get("date") is not None and not _full_date(d.get("date")):
            errors.append(f"{d['id']}.date: data ISO oppure null")
        elif _full_date(d.get("date")) and _full_date(ctx.get("as_of")) and d["date"] > ctx["as_of"]:
            errors.append(f"{d['id']}.date: successiva alla data di analisi")
        if not isinstance(d.get("examined"), bool):
            errors.append(f"{d['id']}.examined: true o false")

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

    # scenari
    sl = doc.get("scenarios")
    if not isinstance(sl, list):
        errors.append("scenarios: elenco richiesto (anche vuoto)")
        sl = []
    n_computed = n_data_blocked = n_na = n_pct_computed = 0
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
        if not (data_ok or pct_ok):
            n_data_blocked += 1
            if result is not None:
                errors.append(f"{tag}.result: senza valutazione, importi e numero di azioni non si calcola (result null)")
            if status != "MANCANTE":
                errors.append(f"{tag}.status: MANCANTE quando mancano dati per il calcolo")
            continue
        if outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI"):
            if result is not None:
                errors.append(f"{tag}.result: con esito {outcome} non si calcola (result null)")
            continue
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

    # coerenza dell'esito
    if outcome in OUTCOMES:
        blocked = outcome in ("BLOCCATO_DA_DATI", "BLOCCATO_DA_FONTI")
        if not blocked and n_computed == 0 and (n_data_blocked or not sl):
            errors.append("outcome: senza alcuno scenario calcolabile per mancanza di dati usare BLOCCATO_DA_DATI")
        if outcome == "BLOCCATO_DA_DATI" and n_computed == 0 and not (n_data_blocked or not sl):
            errors.append("outcome BLOCCATO_DA_DATI: nessun dato mancante rilevato")
        if outcome == "BLOCCATO_DA_FONTI":
            if any(_doc_verifies(d) for d in docs.values()):
                errors.append("outcome BLOCCATO_DA_FONTI: sono presenti documenti esaminati e datati")
            if n_data_blocked or not sl:
                errors.append("outcome BLOCCATO_DA_FONTI: mancano anche dati per il calcolo, usare BLOCCATO_DA_DATI")
        if outcome == "COMPLETO":
            if n_pct_computed:
                errors.append("outcome COMPLETO incompatibile con quote solo percentuali (numero di azioni non noto): usare PARZIALE")
            if per_unknown or per_present:
                errors.append("outcome COMPLETO incompatibile con perimetro ignoto o con strumenti fuori modello (SAFE, convertibili, preferenze, secondari, diritti speciali)")
            if n_data_blocked or n_na or not n_computed:
                errors.append("outcome COMPLETO richiede almeno uno scenario e tutti gli scenari calcolati")
            if ctx.get("currency") is None:
                errors.append("outcome COMPLETO incompatibile con valuta non fornita")
            if pct_incoherent:
                errors.append("outcome COMPLETO incompatibile con quote percentuali che non sommano al 100%")
            relied = [(h.get("id"), h.get("status")) for h in hl if isinstance(h, dict)]
            relied.append(("option_pool", pool.get("status") if isinstance(pool, dict) else None))
            if isinstance(per, dict):
                relied += [(f"perimeter.{k}", per[k].get("status")) for k in PERIMETER_KEYS if isinstance(per.get(k), dict)]
            for s in sl:
                if isinstance(s, dict) and s.get("status") == "IPOTESI" and s.get("result") is not None:
                    t = s.get("terms")
                    relied.append((f"{s.get('id')}.terms", t.get("status") if isinstance(t, dict) else None))
            for name, st in relied:
                if st not in ("VERIFICATO", "DICHIARATO"):
                    errors.append(f"outcome COMPLETO: {name} deve essere VERIFICATO o DICHIARATO con riferimento (per gli scenari: terms con i termini del round), trovato {st!r}")
            if any(st == "DICHIARATO" for _, st in relied) and not (isinstance(doc.get("gaps"), list) and doc["gaps"] and all(_text(g) for g in doc["gaps"])):
                errors.append("outcome COMPLETO con dati solo DICHIARATI: gaps con le verifiche da fare richiesti (i risultati restano IPOTESI)")
    return errors


def _check_result(tag, r, exp, errors):
    checks = (("post_money", TOL_MONEY), ("price_per_share", TOL_PRICE), ("new_investor_shares", TOL_SHARES),
              ("new_pool_shares", TOL_SHARES), ("post_total_shares", TOL_SHARES),
              ("new_investor_pct", TOL_FRACTION), ("pool_post_pct", TOL_FRACTION))
    for k, tol in checks:
        if exp[k] is None:
            if r.get(k) is not None:
                errors.append(f"{tag}.result.{k}: con quote solo percentuali va null (nessun prezzo per azione né numero di azioni), trovato {r.get(k)!r}")
        elif not _close(r.get(k), exp[k], tol):
            errors.append(f"{tag}.result.{k}: ricalcolato {exp[k]!r}, trovato {r.get(k)!r}")
    own = r.get("ownership")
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


def main(argv):
    if len(argv) != 2:
        print("uso: validate_cap_table.py <scheda.json>", file=sys.stderr)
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
