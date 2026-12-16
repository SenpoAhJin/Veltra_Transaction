from pathlib import Path
import tempfile
import unittest
import importlib.util

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'apply_payment_links_ui.py'
spec=importlib.util.spec_from_file_location('veltra_link_patch',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

class ApplyTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        (self.root/'backend'/'ui').mkdir(parents=True)
        (self.root/'backend'/'app.py').write_text('''UI_DIR = Path(__file__).parent / "ui"\napp.mount("/assets", StaticFiles(directory=UI_DIR), name="assets")\n@app.get("/payments", response_class=HTMLResponse)\ndef payments():\n    return None\n''',encoding='utf-8')
        (self.root/'backend'/'ui'/'workspace.html').write_text('<a href="/payment-demo">Run Payment Demo</a>',encoding='utf-8')
    def tearDown(self):self.temp.cleanup()
    def test_dry_run_is_read_only(self):
        self.assertEqual(mod.integrate(self.root,SCRIPT.parent,True),5)
        self.assertNotIn('VELTRA_PAYMENT_LINKS', (self.root/'backend'/'app.py').read_text())
    def test_install_is_idempotent(self):
        self.assertEqual(mod.integrate(self.root,SCRIPT.parent),5)
        self.assertEqual(mod.integrate(self.root,SCRIPT.parent,True),0)
        self.assertEqual(mod.integrate(self.root,SCRIPT.parent),0)
        self.assertEqual((self.root/'backend'/'app.py').read_text().count(mod.ROUTE_MARKER),1)
    def test_rejects_conflicting_route(self):
        p=self.root/'backend'/'app.py';p.write_text(p.read_text()+'\n@app.get("/payment-links")\ndef different():pass\n')
        with self.assertRaises(ValueError):mod.integrate(self.root,SCRIPT.parent)
    def test_preserves_existing_other_routes(self):
        self.assertEqual(mod.integrate(self.root,SCRIPT.parent),5)
        self.assertIn('def payments()', (self.root/'backend'/'app.py').read_text())
        self.assertIn('payment-demo', (self.root/'backend'/'ui'/'workspace.html').read_text())

if __name__=='__main__':unittest.main()
