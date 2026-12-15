import unittest
from scripts.dilution import simulate
class Dilution(unittest.TestCase):
    def test_round(self):
        result=simulate(4000000,1000000,{'A':.6,'B':.4})
        self.assertEqual(result['post_money'],5000000)
        self.assertAlmostEqual(result['existing']['A'],.48)
        self.assertAlmostEqual(result['existing']['B'],.32)
        self.assertAlmostEqual(result['new_investor'],.2)
        self.assertAlmostEqual(sum(result['existing'].values())+result['new_investor'],1)
    def test_invalid(self):
        for args in [(0,1,{'A':1}),(1,True,{'A':1}),(1,1,{'A':.8}),(1,1,{'A':float('nan')}),(1,1,{'A':True}),(1e308,1e308,{'A':1})]:
            with self.assertRaises(ValueError): simulate(*args)


from scripts.dilution import compute, compute_pct, investor_only  # noqa: E402


class Engine(unittest.TestCase):
    """Motore unico: azioni intere per difetto, residuo dichiarato, pool nel pre-money."""

    def test_integer_shares_and_residual(self):
        r = compute({"A": 5000000, "B": 3000000, "C": 1000000}, 500000, 9000000, 3000000)
        self.assertEqual(r["new_investor_shares"], 3166666)
        self.assertEqual(r["post_total_shares"], 12666666)
        self.assertEqual(r["new_pool_shares"], 0)
        self.assertAlmostEqual(r["price_per_share"], 9000000 / 9500000)
        self.assertEqual(r["rounding"]["rule"], "per_difetto")
        self.assertAlmostEqual(r["rounding"]["residual_amount"], 3000000 - 3166666 * r["price_per_share"])
        self.assertTrue(0 <= r["rounding"]["residual_amount"] < r["price_per_share"])
        total = sum(r["ownership"].values()) + r["new_investor_pct"] + r["pool_post_pct"]
        self.assertAlmostEqual(total, 1)

    def test_pool_in_pre_money(self):
        r = compute({"A": 5000000, "B": 3000000, "C": 1000000}, 500000, 9000000, 3000000, 0.10)
        self.assertEqual(r["new_pool_shares"], 884615)
        self.assertEqual(r["new_investor_shares"], 3461538)
        # il prezzo usa le azioni pre-money interamente diluite, pool nuovo incluso
        self.assertAlmostEqual(r["price_per_share"], 9000000 / (9000000 + 500000 + 884615))

    def test_exact_division_has_zero_residual(self):
        r = compute({"A": 6000, "B": 4000}, 0, 4000000, 1000000)
        self.assertEqual(r["new_investor_shares"], 2500)
        self.assertEqual(r["rounding"]["residual_amount"], 0)
        self.assertAlmostEqual(r["new_investor_pct"], 0.2)

    def test_matches_simulate_without_pool(self):
        r = compute({"A": 6000, "B": 4000}, 0, 4000000, 1000000)
        s = simulate(4000000, 1000000, {"A": .6, "B": .4})
        for k in ("A", "B"):
            self.assertAlmostEqual(r["ownership"][k], s["existing"][k])

    def test_investor_only(self):
        r = investor_only(4000000, 1000000)
        self.assertEqual(r["post_money"], 5000000)
        self.assertAlmostEqual(r["new_investor_pct"], 0.2)
        self.assertIsNone(r["ownership"]); self.assertIsNone(r["rounding"])
        for args in [(0, 1), (1, -1), (True, 1), (float("inf"), 1)]:
            with self.assertRaises(ValueError):
                investor_only(*args)

    def test_pct_engine_has_no_rounding(self):
        self.assertIsNone(compute_pct({"A": .6, "B": .4}, 0.0, 4000000, 1000000)["rounding"])
