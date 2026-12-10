import unittest,tempfile,json
from pathlib import Path
from preserve import *
class Tests(unittest.TestCase):
 def test_catalog(self):
  with tempfile.TemporaryDirectory() as t:
   d=db_open(Path(t))
   with d:
    add(d,{'publishedfileid':'1','tags':[{'tag':'Build 41'},{'tag':'Build 42'}],'children':[{'publishedfileid':'2'}]})
    add(d,{'publishedfileid':'1','tags':[{'tag':'Build 41'}]})
   self.assertEqual(d.execute('select count(*) from items').fetchone()[0],2)
   self.assertEqual(d.execute("select compatibility from items where id='1'").fetchone()[0],'B41-tagged')
   d.close()
 def test_snapshot(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t); src=p/'src'; src.mkdir(); (src/'a').write_text('one'); dst=p/'dest'
   snapshot(src,dst); snapshot(src,dst)
   self.assertEqual(manifest(dst/'files'),json.loads((dst/'manifest.json').read_text()))
   (src/'a').write_text('two')
   with self.assertRaises(RuntimeError): snapshot(src,dst)
 def test_classify(self):
  self.assertEqual(classify({}),'unknown'); self.assertEqual(classify({'tags':[{'tag':'Build 42'}]}),'B42-tagged-unconfirmed')
if __name__=='__main__': unittest.main()
