"""Keeps the drawing-set design intact no matter what pushes to this repo.

1. Every design file listed in manifest.json is restored to its locked blob; design files
   added outside the manifest (e.g. a bulk script re-adding main.css) are deleted, except new
   shortcodes, which are accepted into the manifest (posts may need them to build) and flagged once.
2. Article content is normalised: <style> blocks and decorative inline styles are stripped,
   old key-takeaway boxes become plain markup.

A deliberate design change updates manifest.json in the same commit (tmp/hiredesign/lock.py
locally, or push_clones.py --design), so the guard accepts it.
"""
import json, os, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name('manifest.json')


def git(*a, binary=False):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, check=True)
    return r.stdout if binary else r.stdout.decode('utf-8')


def committed(prefixes):
    out = {}
    for line in git('ls-tree', '-r', 'HEAD', '--', *prefixes).splitlines():
        meta, path = line.split('\t', 1)
        out[path] = meta.split()[2]
    return out


def guard_files():
    m = json.loads(MANIFEST.read_text(encoding='utf-8'))
    now = committed(m['protected'])
    restored, removed, flagged = [], [], []
    for path, sha in m['files'].items():
        if now.get(path) != sha:
            data = git('cat-file', 'blob', sha, binary=True)
            p = ROOT / path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            restored.append(path)
    for path in now:
        if path not in m['files']:
            if path.startswith('layouts/shortcodes/'):
                flagged.append(path)
                m['files'][path] = now[path]
                continue
            (ROOT / path).unlink(missing_ok=True)
            removed.append(path)
    if flagged:
        MANIFEST.write_text(json.dumps(m, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return restored, removed, flagged


STYLE_BLOCK = re.compile(r'<style\b[^>]*>.*?</style>[ \t]*(\r?\n)?', re.S | re.I)
KT_LABEL = re.compile(r'<div\s+style="[^"]*">\s*Key takeaways\s*</div>', re.I)
TAG = re.compile(r'<[a-zA-Z][^<>]*\sstyle="[^"]*"[^<>]*>')
STYLE_ATTR = re.compile(r'\s+style="([^"]*)"')
WIDTH_ONLY = re.compile(r'\s*width:\s*[\d.]+%;?\s*')


def clean_tag(m):
    tag = m.group(0)
    s = STYLE_ATTR.search(tag)
    if s and WIDTH_ONLY.fullmatch(s.group(1)):
        return tag
    return STYLE_ATTR.sub('', tag)


def guard_content():
    changed = []
    for f in sorted((ROOT / 'content').rglob('*.md')):
        raw = f.read_bytes()
        s = raw.decode('utf-8')
        t = STYLE_BLOCK.sub('', s)
        t = KT_LABEL.sub('<p class="kt-label">Key takeaways</p>', t)
        t = TAG.sub(clean_tag, t)
        if t != s:
            f.write_bytes(t.encode('utf-8'))
            changed.append(str(f.relative_to(ROOT)).replace('\\', '/'))
    return changed


def main():
    restored, removed, flagged = guard_files()
    content = guard_content()
    lines = []
    if restored:
        lines += ['Restored to the locked design:'] + [f'- `{p}`' for p in restored]
    if removed:
        lines += ['Removed (not part of the locked design):'] + [f'- `{p}`' for p in removed]
    if flagged:
        lines += ['New shortcodes kept and added to the manifest so posts using them still build (check their styling):'] + [f'- `{p}`' for p in flagged]
    if content:
        lines += [f'Normalised old inline styles in {len(content)} article(s):'] + [f'- `{p}`' for p in content[:40]]
    report = '\n'.join(lines) or 'No changes needed.'
    print(report)
    out = os.environ.get('GITHUB_OUTPUT')
    if out:
        with open(out, 'a', encoding='utf-8') as fh:
            fh.write(f"changed={'true' if lines else 'false'}\n")
            fh.write(f"reverted={'true' if restored or removed or flagged else 'false'}\n")
    (Path(os.environ.get('RUNNER_TEMP', ROOT)) / 'guard_report.md').write_text(
        'Something pushed changes to the locked drawing-set design files. The design guard put them back.\n\n'
        + report + '\n\nIf the change was intended, update `.github/design-guard/manifest.json` in the same commit.\n',
        encoding='utf-8')
    summary = os.environ.get('GITHUB_STEP_SUMMARY')
    if summary:
        with open(summary, 'a', encoding='utf-8') as fh:
            fh.write(report + '\n')


if __name__ == '__main__':
    sys.exit(main())
