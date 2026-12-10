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
