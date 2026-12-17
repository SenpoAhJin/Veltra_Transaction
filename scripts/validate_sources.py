"""Required CI source/credential checks; report paths, never matched secret values."""
import ast
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main():
    tracked = subprocess.check_output(['git', 'ls-files'], cwd=ROOT, text=True).splitlines()
    python_files = [ROOT / p for p in tracked if p.endswith('.py')]
    javascript = [ROOT / p for p in tracked if p.endswith(('.js', '.mjs'))]
    for path in python_files:
        try:
            ast.parse(path.read_text(encoding='utf-8-sig'), filename=str(path.relative_to(ROOT)))
        except SyntaxError as error:
            raise RuntimeError('Python syntax check failed: ' + str(path.relative_to(ROOT)) + ':' + str(error.lineno)) from None
    for path in javascript:
        result = subprocess.run(['node', '--check', str(path)], cwd=ROOT, capture_output=True)
        if result.returncode:
            # Source lines could contain accidentally committed credentials; omit them.
            raise RuntimeError('JavaScript syntax check failed: ' + str(path.relative_to(ROOT)))
    subprocess.run(['git', 'diff', '--check'], cwd=ROOT, check=True, capture_output=True)
    subprocess.run(['git', 'show', '--format=', '--check', 'HEAD'], cwd=ROOT, check=True, capture_output=True)
    from veltra.cli import _git_secret_scan
    findings = _git_secret_scan(ROOT)
    if findings:
        for label, path in findings:
            print(label + ': ' + path, file=sys.stderr)
        raise RuntimeError('Credential-pattern check failed; matched values were not printed')
    print(f'Source checks passed: {len(python_files)} Python modules, {len(javascript)} JavaScript files, Git whitespace and credential patterns.')


if __name__ == '__main__':
    main()
