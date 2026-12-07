#!/usr/bin/env python3
"""K-A.9 test (rebuilt 07/12 after the original was lost, #102). Usage: test_sources_plan.py <gmk.py>. Throwaway Project (DECISIONS '## Gap' table with part IDs MX400 / LM3886, a doc naming 'topic 83'
next to a forum index.php URL, sync_map UNVERIFIED row). Checks, in order: (1) `sources plan` writes search_plan.tsv with an OPEN row for index.php?topic=83.0 (class designer-forum) and a GREP row;
(2) `sources log` with --plan REFUSES evidence holding none of the gap keywords; (3) refuses class=repo evidence without a '$ grep' line; (4) accepts evidence with a keyword, writes sha + ev file, and the plan row
turns DONE; (5) `sources grep` logs a repo row whose evidence has the '$ grep' line; (6) `sources audit` FAILs on a tampered evidence file (sha mismatch) and on missing classes. FAIL on a gmk.py without
plan/log/grep or without the keyword/grep gates; PASS on the current one."""
import os, re, subprocess, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
t = tempfile.mkdtemp(); P = os.path.join(t, 'proj'); os.makedirs(P + '/docs')
open(P + '/DECISIONS.md', 'w').write('# Testgear 0.1\n\n## Gap\n\n| Gap | Cần | Nguồn |\n|---|---|---|\n| Output stage | MX400 bias, LM3886 limit | forum |\n')
open(P + '/docs/leads.md', 'w').write('# Leads\n\nThe MX400 thread: https://forum.example.com/index.php?topic=17.0 and see topic 83 for the LM3886 bias notes.\n')
open(P + '/sync_map.tsv', 'w').write('MX400_BIAS\t-\tbias\tUNVERIFIED\t12\n')
def run(*a, cwd=None):
    r = subprocess.run([sys.executable, '-I', G, *a, '--root', P], capture_output=True, text=True, cwd=cwd or t); return r.returncode, r.stdout + r.stderr
rc, o = run('sources', 'plan')
chk('plan rc 0 and writes sources/search_plan.tsv', rc == 0 and os.path.isfile(P + '/sources/search_plan.tsv'))
m = re.search(r'^OPEN (P[0-9A-F]+) \[designer-forum\] (\S*topic=83\.0)', o, re.M)
chk('plan has an OPEN row for index.php?topic=83.0 (designer-forum)', bool(m))
g = re.search(r'^GREP (P[0-9A-F]+) \[repo\]', o, re.M)
chk('plan has a GREP row for the repo class', bool(g))
if m:
    pid, url = m.group(1), m.group(2)
    open(t + '/blank.txt', 'w').write('Access denied. Please log in to continue. ' * 3)
    rc, o = run('sources', 'log', 'designer-forum', url, '--evidence', t + '/blank.txt', '--result', 'FOUND', '--plan', pid)
    chk('log --plan refuses evidence with no gap keyword (rc != 0)', rc != 0 and 'none of the gap keywords' in o)
    open(t + '/page.txt', 'w').write('Thread 83: LM3886 bias notes, MX400 stage idles at 20 mA per the builder.\n')
    rc, o = run('sources', 'log', 'repo', 'grep:MX400', '--evidence', t + '/page.txt', '--result', 'FOUND')
    chk('class=repo evidence without "$ grep" line refused', rc != 0 and 'grep' in o)
    rc, o = run('sources', 'log', 'designer-forum', url, '--evidence', t + '/page.txt', '--result', 'FOUND', '--plan', pid)
    chk('log --plan accepts evidence with a gap keyword (rc 0)', rc == 0 and 'logged S001' in o)
    chk('evidence copied to sources/ev/S001.txt', os.path.isfile(P + '/sources/ev/S001.txt'))
    rc, o = run('sources', 'plan'); chk('plan row %s is DONE after logging' % pid, re.search(r'^OPEN %s ' % pid, o, re.M) is None)
if g:
    rc, o = run('sources', 'grep', '--plan', g.group(1))
    chk('sources grep logs a repo row (rc 0)', rc == 0 and re.search(r'logged S\d+ \[repo\]', o) is not None)
    ev = [f for f in os.listdir(P + '/sources/ev') if f.startswith('S')]
    chk('repo evidence has the "$ grep" line', any(open(P + '/sources/ev/' + f).read().find('$ grep') >= 0 for f in ev))
rc, o = run('sources', 'audit'); chk('audit FAIL while classes are missing (rc 1)', rc == 1 and 'no row in search_log.tsv' in o)
if m and os.path.isfile(P + '/sources/ev/S001.txt'):
    open(P + '/sources/ev/S001.txt', 'a').write('tampered\n')
    rc, o = run('sources', 'audit'); chk('audit FAIL on a tampered evidence file (sha mismatch)', rc == 1 and re.search(r'sha', o, re.I) is not None)
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
