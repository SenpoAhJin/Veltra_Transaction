from pathlib import Path
import tempfile
import unittest
import sys
import importlib.util
spec=importlib.util.spec_from_file_location('payment_demo_installer',Path(__file__).resolve().parents[1]/'scripts/apply_payment_demo_ui.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
apply=module.apply

class PaymentDemoInstallerTests(unittest.TestCase):
    def make_project(self,root):
        project=Path(root)
        ui=project/'backend'/'ui'
        ui.mkdir(parents=True)
        (project/'backend'/'app.py').write_text('app.mount("/assets",...)\n# payment-demo.html',encoding='utf-8')
        (ui/'payment-demo.html').write_text('<html>old demo</html>',encoding='utf-8')
        (ui/'payment-demo.js').write_text('const old=true',encoding='utf-8')
        return project
    def test_dry_run_does_not_modify(self):
        with tempfile.TemporaryDirectory() as d:
            project=self.make_project(d)
            result=apply(project,True)
            self.assertEqual(len(result),3)
            self.assertEqual((project/'backend/ui/payment-demo.html').read_text(encoding='utf-8'),'<html>old demo</html>')
    def test_apply_then_idempotent(self):
        with tempfile.TemporaryDirectory() as d:
            project=self.make_project(d)
            result=apply(project)
            self.assertEqual(len(result),3)
            self.assertIn('Payment Fee Breakdown',(project/'backend/ui/payment-demo.html').read_text(encoding='utf-8'))
            self.assertEqual(apply(project),[])
            backups=list((project/'.artifacts').glob('payment-demo-ui-backup-*'))
            self.assertEqual(len(backups),1)
            self.assertEqual((backups[0]/'payment-demo.html').read_text(encoding='utf-8'),'<html>old demo</html>')
    def test_refuse_unknown_layout(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError):apply(Path(d))

if __name__=='__main__':unittest.main()


def test_routed_layout_and_no_unexpected_changes(tmp_path):
    project=tmp_path/'project';ui=project/'backend/ui';ui.mkdir(parents=True)
    (project/'backend/app.py').write_text('app.mount("/assets",...)\nfrom backend.platform_fees import router as fees_router',encoding='utf-8')
    (project/'backend/platform_fees.py').write_text("@router.get('/payment-demo', response_class=HTMLResponse)\n# payment-demo.html",encoding='utf-8')
    for name in ('payment-demo.html','payment-demo.js'):(ui/name).write_text('previous',encoding='utf-8')
    untouched=ui/'checkout.js';untouched.write_text('preserve checkout',encoding='utf-8')
    assert len(apply(project,True))==3
    assert not (project/'.artifacts').exists()
    assert len(apply(project))==3
    assert apply(project,True)==[]
    assert untouched.read_text(encoding='utf-8')=='preserve checkout'
    (project/'backend/platform_fees.py').write_text('# no route',encoding='utf-8')
    import pytest
    with pytest.raises(RuntimeError):apply(project)
