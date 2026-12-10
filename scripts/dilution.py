import math

def simulate(pre_money, investment, holdings):
    def finite(x):
        return type(x) in (float,int) and math.isfinite(x)
    if not finite(pre_money) or not finite(investment) or pre_money <= 0 or investment <= 0:
        raise ValueError('positive finite values required')
    if not isinstance(holdings,dict) or not holdings or any(not isinstance(k,str) or not k.strip() or not finite(v) or not 0 <= v <= 1 for k,v in holdings.items()):
        raise ValueError('invalid holdings')
    if not math.isclose(math.fsum(holdings.values()),1,rel_tol=0,abs_tol=1e-9):
        raise ValueError('initial holdings must sum to one')
    post = pre_money + investment
    if not math.isfinite(post): raise ValueError('overflow')
    return {'post_money':post,'existing':{k:v*(pre_money/post) for k,v in holdings.items()},'new_investor':investment/post}
