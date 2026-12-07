#!/usr/bin/env python3
"""L45 test. Usage: test_release_verdict.py <gmk.py>. `check --release` read product evidence files only for existence; an audit4b/verify_cpp file whose own verdict is SỬA/FAIL passed the gate. Now
release_verdict_bad(): (A) file with '=> SỬA' and no ACCEPT line -> message; (B) same file + DECISIONS line `ACCEPT audit4b_x.txt: <reason >= 15 chars>` -> []; (C) ACCEPT with an empty/short reason -> message;
(D) clean file (all '=> BỎ QUA' / '=> PASS') -> []; (E) a 'FAIL ...' line is caught. FAIL (rc1) on a gmk.py without the function / the gate; PASS on the current one."""
import importlib.util, os, sys, tempfile
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
sys.path.insert(0, os.path.dirname(G))
spec = importlib.util.spec_from_file_location('gmk_rv', G); gm = importlib.util.module_from_spec(spec); sys.modules['gmk_rv'] = gm; spec.loader.exec_module(gm)
t = tempfile.mkdtemp()
def mk(name, body): p = os.path.join(t, name); open(p, 'w', encoding='utf8').write(body); return p
bad = mk('audit4b_x.txt', '## level 0 dBu\n=> BỎ QUA\nH4 -71.9 / -83.3 SỬA\n=> SỬA\n')
chk('A: => SỬA without ACCEPT is reported', len(gm.release_verdict_bad(bad, 'no accept here')) == 1)
chk('B: ACCEPT <file>: <reason> clears it', gm.release_verdict_bad(bad, '- ACCEPT audit4b_x.txt: H4 0 dBu Oracle -71.9 vs floor -72.0, 0.1 dB above floor, below audibility') == [])
chk('B2: ACCEPT tests/<file>: <reason> (path form) clears it', gm.release_verdict_bad(bad, '- ACCEPT tests/audit4b_x.txt: H4 0 dBu Oracle -71.9 vs floor -72.0, 0.1 dB above floor') == [])
chk('C: ACCEPT with a short reason does not clear it', len(gm.release_verdict_bad(bad, 'ACCEPT audit4b_x.txt: ok')) == 1)
chk('D: clean file passes', gm.release_verdict_bad(mk('audit4b_ok.txt', '=> BỎ QUA\n=> PASS\n'), '') == [])
chk('E: a FAIL line is caught', len(gm.release_verdict_bad(mk('verify_cpp_f.txt', 'null -50 dB\nFAIL verify-cpp: null above -120\n'), '')) == 1)
vc = mk('verify_cpp_g.txt', 'MAIN : null -198 dB (PASS <= -120 dB)\noracle ngspice: gain diff 0.0826 dB (FAIL: gain <= 0.05 dB; each harmonic <= 0.2 dB)\nrc=1\n')
chk('F: verify-cpp with "(FAIL: ...)" and rc=1 is caught (was a gate hole)', len(gm.release_verdict_bad(vc, '')) == 1)
chk('G: ... and ACCEPTed with a reason it clears', gm.release_verdict_bad(vc, 'ACCEPT tests/verify_cpp_g.txt: gain 0.082 dB < 0.1 dB ear, harm 0.56 dB < 1 dB ear table') == [])
print('FAIL: ' + '; '.join(fails) if fails else 'PASS'); sys.exit(1 if fails else 0)
