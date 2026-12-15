"""Motore unico della cap table (round equity primario semplice).

Usato dalla skill vc-cap-table-simulator e dal suo validatore (scripts/validate_cap_table.py): ogni cifra della scheda
viene da queste funzioni, mai da calcoli a mano.

- simulate: quote frazionarie (contratto comune, esempio V=4000000, I=1000000, A 60%, B 40%);
- compute: azioni o quote, pool opzioni nel pre-money, prezzo per azione, con la regola di arrotondamento;
- compute_pct: sole quote percentuali post-round quando il numero di azioni non è noto;
- investor_only: sola quota del nuovo investitore quando la cap table non è nota.

Regola di arrotondamento (compute): le azioni sono intere e si arrotondano per difetto.
1. nuove azioni del pool = floor(p·N − P0), con N = E/(1−i−p) (nessun pool obiettivo: 0);
2. azioni pre-money interamente diluite = E + P0 + nuove azioni del pool;
3. prezzo per azione = V / azioni pre-money interamente diluite (non arrotondato);
4. nuove azioni dell'investitore = floor(I / prezzo); il residuo I − azioni × prezzo è dichiarato in
   rounding.residual_amount (non investito in azioni: si decide nei documenti del round);
5. quote post-round = azioni / totale azioni post-round.
Per una S.r.l. le «azioni» sono unità di quota (per esempio euro di capitale nominale) e il prezzo è per unità.
"""
import math

TOL_SHARES = 1e-6


def _finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def _pos(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def simulate(pre_money, investment, holdings):
    if not _finite(pre_money) or not _finite(investment) or pre_money <= 0 or investment <= 0:
        raise ValueError('positive finite values required')
    if not isinstance(holdings, dict) or not holdings or any(not isinstance(k, str) or not k.strip() or not _finite(v) or not 0 <= v <= 1 for k, v in holdings.items()):
        raise ValueError('invalid holdings')
    if not math.isclose(math.fsum(holdings.values()), 1, rel_tol=0, abs_tol=1e-9):
        raise ValueError('initial holdings must sum to one')
    post = pre_money + investment
    if not math.isfinite(post):
        raise ValueError('overflow')
    return {'post_money': post, 'existing': {k: v * (pre_money / post) for k, v in holdings.items()}, 'new_investor': investment / post}


def investor_only(pre_money, investment):
    """Sola quota del nuovo investitore i = I/(V+I) e post-money, senza cap table (nessuna quota dei soci)."""
    if not _pos(pre_money) or not _pos(investment):
        raise ValueError("valutazione pre-money e investimento devono essere positivi e finiti")
    return {
        "post_money": pre_money + investment,
        "price_per_share": None,
        "new_investor_shares": None,
        "new_pool_shares": None,
        "post_total_shares": None,
        "new_investor_pct": investment / (pre_money + investment),
        "pool_post_pct": None,
        "ownership": None,
        "rounding": None,
    }


def compute(shares, existing_pool, pre_money, investment, pool_target=None):
    """Round equity primario semplice con pool opzioni nel pre-money e azioni intere (regola nel docstring del modulo).

    shares: {id: azioni intere > 0}; existing_pool: azioni intere >= 0 (già presenti);
    pool_target: None (nessun top-up) oppure quota del pool (esistente + nuovo) sul post-round interamente diluito,
    creato nel pre-money: pesa solo sui soci preesistenti.
    """
    if not _pos(pre_money) or not _pos(investment):
        raise ValueError("valutazione pre-money e investimento devono essere positivi e finiti")
    if not isinstance(shares, dict) or not shares or not all(_pos(s) for s in shares.values()):
        raise ValueError("serve almeno un socio e ogni numero di azioni deve essere positivo")
    if not isinstance(existing_pool, (int, float)) or isinstance(existing_pool, bool) or not math.isfinite(existing_pool) or existing_pool < 0:
        raise ValueError("pool esistente: numero non negativo richiesto")
    e = math.fsum(shares.values())
    i = investment / (pre_money + investment)
    if pool_target is None:
        new_pool_exact = 0.0
    else:
        if not isinstance(pool_target, (int, float)) or isinstance(pool_target, bool) or not 0 < pool_target < 1:
            raise ValueError("pool_target_post_pct deve essere tra 0 e 1 (esclusi) oppure null")
        if i + pool_target >= 1:
            raise ValueError("quota investitore e pool obiettivo non lasciano quota ai soci esistenti")
        n = e / (1 - i - pool_target)
        new_pool_exact = pool_target * n - existing_pool
        if new_pool_exact < -0.5:
            raise ValueError("il pool esistente supera già l'obiettivo post-round")
        new_pool_exact = max(new_pool_exact, 0.0)
    new_pool = math.floor(new_pool_exact + TOL_SHARES)
    pre_fd = e + existing_pool + new_pool
    price = pre_money / pre_fd
    inv_exact = investment / price
    inv_shares = math.floor(inv_exact + TOL_SHARES)
    total = pre_fd + inv_shares
    as_int = lambda x: int(x) if float(x).is_integer() else x
    return {
        "post_money": pre_money + investment,
        "price_per_share": price,
        "new_investor_shares": inv_shares,
        "new_pool_shares": new_pool,
        "post_total_shares": as_int(total),
        "new_investor_pct": inv_shares / total,
        "pool_post_pct": (existing_pool + new_pool) / total,
        "ownership": {k: s / total for k, s in shares.items()},
        "rounding": {"rule": "per_difetto", "residual_amount": investment - inv_shares * price},
    }


def compute_pct(pcts, pool_pct, pre_money, investment, pool_target=None, tol_sum=1e-5):
    """Quote percentuali post-round senza numero di azioni (nessun prezzo per azione).

    pcts: {id: frazione} dei soci sul capitale pre-round interamente diluito; pool_pct: frazione del pool
    esistente sullo stesso capitale (0.0 se pool zero dichiarato); le quote più il pool sommano a 1.
    Stesso modello di compute: pool obiettivo nel pre-money, pesa solo sui soci preesistenti.
    """
    if not _pos(pre_money) or not _pos(investment):
        raise ValueError("valutazione pre-money e investimento devono essere positivi e finiti")
    if not isinstance(pcts, dict) or not pcts or not all(_pos(x) and x <= 1 for x in pcts.values()):
        raise ValueError("serve almeno un socio e ogni quota deve essere in (0, 1]")
    if not isinstance(pool_pct, (int, float)) or isinstance(pool_pct, bool) or not 0 <= pool_pct < 1:
        raise ValueError("pool esistente: frazione in [0, 1) richiesta")
    a = math.fsum(pcts.values())
    if abs(a + pool_pct - 1) > tol_sum:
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
        if existing_post > pool_target + 1e-6:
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
        "rounding": None,
    }
