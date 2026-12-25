import unittest
from chartpro.service import validate_page
class ChartValues(unittest.TestCase):
    def test_values(self):
        r=dict(t=1,o=2,h=3,l=1,c=2,v=None)
        validate_page([r],0,2,1)
        for patch in (dict(h=0),dict(l=4),dict(c=float('nan')),dict(v=-1),dict(v=True),dict(o=None)):
            with self.subTest(patch=patch),self.assertRaises(ValueError):validate_page([{**r,**patch}],0,2,1)
        with self.assertRaises(ValueError):validate_page([None],0,2,1)
