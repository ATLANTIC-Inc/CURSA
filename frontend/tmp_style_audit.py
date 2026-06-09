import os
import re

root = r'c:/Users/Никита/CURSA/frontend/src'
pat_dark = re.compile(r'(#0a0a0a|#111|#000|#fff|rgba\(255\s*,\s*255\s*,\s*255|rgba\(0\s*,\s*0\s*,\s*0)', re.I)
pat_bold = re.compile(r'fontWeight\s*:\s*(700|800|900|"bold"|\'bold\')|font-bold', re.I)

rows = []
for dp, _, files in os.walk(root):
    for fn in files:
        if not fn.endswith(('.js', '.jsx', '.ts', '.tsx', '.css')):
            continue
        p = os.path.join(dp, fn)
        try:
            with open(p, 'r', encoding='utf-8') as f:
                t = f.read()
        except Exception:
            continue

        rel = os.path.relpath(p, root).replace('\\', '/')
        dark = len(pat_dark.findall(t))
        bold = len(pat_bold.findall(t))
        shadow = t.count('boxShadow') + len(re.findall(r'shadow-(sm|md|lg|xl|2xl)', t))
        total = dark + bold + shadow
        if total:
            rows.append((total, rel, dark, bold, shadow))

for total, rel, dark, bold, shadow in sorted(rows, reverse=True)[:50]:
    print(f'{rel} :: total={total} dark={dark} bold={bold} shadow={shadow}')
