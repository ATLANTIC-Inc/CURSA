"""Count POST issues by rule name."""
import sys, re, subprocess
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

r = subprocess.run(
    ['python', 'diagnose.py',
     r'C:\Users\Никита\CURSA\thesis\VKR_output.docx'],
    capture_output=True, text=True,
    encoding='utf-8', errors='replace',
)
lines = (r.stdout + r.stderr).splitlines()

post_section = False
counts: dict = {}
for line in lines:
    if 'POST-CORRECTION' in line:
        post_section = True
    elif 'DIFF SUMMARY' in line:
        break
    if not post_section:
        continue
    m = re.search(r'\[(WARNING|ERROR|CRITICAL|INFO)\s*\]\s+(.+?)\s+@', line)
    if m:
        sev, rule = m.group(1), m.group(2).strip()
        key = f'[{sev}] {rule}'
        counts[key] = counts.get(key, 0) + 1

for k in sorted(counts):
    print(f'{counts[k]:3d}x  {k}')
