import unittest,re,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'tools'))
from csp_audit import HTML,frame_text,check
class HF2Audit(unittest.TestCase):
 @classmethod
 def setUpClass(cls): cls.s=HTML.read_text(encoding='utf8');cls.frame=frame_text(cls.s)
 def test_modal_description_not_entire_interactive_body(self):
  m=re.search(r'<div id="modal"[^>]*>',self.s);self.assertIn('aria-labelledby="modalTitle"',m[0]);self.assertNotIn('aria-describedby="modalBody"',m[0])
  self.assertIn('this.previousFocus=document.activeElement',self.s);self.assertIn('previous?.isConnected',self.s)
 def test_style_and_svg(self):
  for t in (self.s,self.frame):
   self.assertNotIn('sf78Never',t);self.assertNotRegex(t,r'''setAttribute\(\s*['"]style['"]''')
  self.assertIn('<rect width="1" height="1" fill="red"/>',self.s)
  self.assertNotIn('table:has(#customAuthQuery)',self.s);self.assertRegex(self.s,r'<table[^>]*class="[^"]*sf-custom-provider-table')
 def test_legacy_route_registry_and_saved_layout(self):
  m=re.search(r'const SF78LegacyRoutes=Object.freeze\((\[.*?\])\.map',self.s);routes=json.loads(m[1]);self.assertEqual(len(routes),16)
  keys={x['page'] for x in routes};self.assertEqual(len(keys),16)
  order=json.loads(re.search(r'const SF78NavOrder=Object.freeze\((\[.*?\])\)',self.s)[1]);self.assertTrue(keys<=set(order))
  self.assertNotIn('data-u457-legacy',self.s);self.assertIn('ids=sf78NavPages(buttons)',self.s)
 def test_csp_exact(self):self.assertEqual(check(self.s),{'script-src':55,'style-src':14})
 def test_dynamic_observer(self):
  self.assertIn('dynamicMismatches',self.s);self.assertIn('attributeFilter:[\'src\',\'type\']',self.s);self.assertIn('frameObserver=monitor(doc)',self.s)
if __name__=='__main__':unittest.main()
