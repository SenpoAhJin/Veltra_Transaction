import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('intelligent_installer',Path(__file__).resolve().parents[1]/'scripts/apply_intelligent_workspace.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)


def test_installer_atomic_refusal_and_repeat(tmp_path):
    directory=tmp_path/'backend/ui';directory.mkdir(parents=True)
    (tmp_path/'backend/app.py').write_text('app=None',encoding='utf-8')
    sources={'workspace.html':'<div id="overview"><div class="metrics"></div></div><form id="ask-form"></form>',
             'workspace.js':"const isPayments = location.pathname === '/payments';",'workspace.css':'#sidebar{}'}
    for name,text in sources.items():(directory/name).write_text(text,encoding='utf-8')
    assert len(mod.apply(tmp_path,True))==3
    assert not (tmp_path/'.artifacts').exists()
    assert len(mod.apply(tmp_path))==3
    assert mod.apply(tmp_path)==mod.apply(tmp_path,True)==[]
    assert len(list((tmp_path/'.artifacts').glob('*/workspace.html')))==1
    for name,marker in mod.MARKERS.items():assert (directory/name).read_text(encoding='utf-8').count(marker)==1
