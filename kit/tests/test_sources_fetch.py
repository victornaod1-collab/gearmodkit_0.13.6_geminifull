#!/usr/bin/env python3
"""L50 test: the kit owns page capture. Usage: test_sources_fetch.py <gmk.py>. Local http.server plays: /ok (long page, keyword MX400, 2 content images), /ua (403 unless browser UA),
/dead (403 always, incl. fake wayback), /wall (200 login wall), /tiny (200, 300 chars, no keyword), /big (200, 6000 chars, no keyword).
Checks: (1) no --quote on a keyword page -> refused, nothing logged; (2) fabricated quote -> refused; (3) real quote -> FOUND, tool=kit-fetch; (4) 403 for default UA -> browser-UA chain recovers;
(5) always-403 -> BLOCKED row rc 2, NOT concluded, class not covered; (6) login wall -> blocked; (7) tiny page no keyword -> BLOCKED, never NOT_FOUND; (8) big page no keyword -> NOT_FOUND;
(9) audit: page with content images needs a paired attach shot; fake 1 KB shot refused; real PNG accepted; (10) `sources log` on forum class = tool=manual -> audit refuses, ACCEPT_SRC releases;
(11) editing the evidence body -> audit FAIL; (12) legacy tool=WebFetch row -> audit FAIL. FAILs on the pre-L50 gmk.py (no fetch/attach, WebFetch rows pass), PASSes on the current one."""
import os, re, subprocess, sys, tempfile, threading, zlib, struct, random
from http.server import BaseHTTPRequestHandler, HTTPServer
G = os.path.abspath(sys.argv[1]); fails = []
def chk(n, ok):
    if not ok: fails.append(n)
LOREM = ('The MX400 output stage idles at twenty milliamps according to the builder, bias set with the trimmer. ' * 3)
FILL = ' '.join('filler%d' % i for i in range(900))
PAGES = {'/ok': f'<html><body><p>{LOREM}</p><p>{FILL}</p><img src="/attachments/scope1.png"><img src="/attachments/scope2.png"><img src="/images/avatar.gif"></body></html>',
         '/ok2': f'<html><body><p>{LOREM}</p><p>{FILL}</p><img src="/attachments/scope1.png"></body></html>',
         '/short': '<html><body>LOGIN REGISTER Home Help Search ' + ('Testing your TS500 MX400 table 1kHz 0.4VAC output 9.2V. ' * 40) + '</body></html>',
         '/wall': '<html><body>Please log in to view this thread. Captcha required.</body></html>',
         '/tiny': '<html><body>Nothing about it here at all.</body></html>',
         '/big': f'<html><body><p>{FILL} {FILL}</p></body></html>',
         '/ua': f'<html><body><p>{LOREM}</p><p>{FILL}</p></body></html>'}
def png(w, h):
    raw = b''.join(b'\x00' + bytes(random.randrange(256) for _ in range(w * 3)) for _ in range(h))
    def ck(tag, d): return struct.pack('>I', len(d)) + tag + d + struct.pack('>I', zlib.crc32(tag + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + ck(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ck(b'IDAT', zlib.compress(raw, 1)) + ck(b'IEND', b'')

PNG1 = png(320, 320)
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        p = self.path.split('?')[0]
        if p.startswith('/web/2/'): p = p[6:]   # fake wayback prefix /web/2/<url path>
        if p.startswith('/http'): p = '/' + p.split('/', 3)[3] if p.count('/') >= 3 else p
        ua = self.headers.get('User-Agent', '')
        if p == '/attachments/scope1.png': self.send_response(200); self.send_header('Content-Type', 'image/png'); self.end_headers(); self.wfile.write(PNG1); return
        if p == '/dead' or (p == '/ua' and 'Mozilla' not in ua) or p not in PAGES: self.send_response(403); self.end_headers(); return
        self.send_response(200); self.send_header('Content-Type', 'text/html'); self.end_headers(); self.wfile.write(PAGES[p].encode())
srv = HTTPServer(('127.0.0.1', 0), H); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{port}'
env = dict(os.environ, GMK_WAYBACK=B + '/web/2/', NO_PROXY='127.0.0.1', no_proxy='127.0.0.1'); env.pop('HTTP_PROXY', None); env.pop('HTTPS_PROXY', None); env.pop('http_proxy', None); env.pop('https_proxy', None)
t = tempfile.mkdtemp(); P = os.path.join(t, 'proj'); os.makedirs(P + '/sources')
open(P + '/DECISIONS.md', 'w').write('# Testgear 0.1\n')
def run(*a):
    r = subprocess.run([sys.executable, '-I', G, *a, '--root', P], capture_output=True, text=True, cwd=t, env=env); return r.returncode, r.stdout + r.stderr
def last():
    r = rows(); return r[-1] if r else [""] * 9
def rows(): 
    f = P + '/sources/search_log.tsv'; return [l.split('\t') for l in open(f).read().splitlines() if l.strip() and not l.startswith('#')] if os.path.isfile(f) else []
try:
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400')
    chk('1 keyword page without --quote refused, nothing logged', rc != 0 and 'quote' in o and len(rows()) == 0)
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400', '--quote', 'The MX400 idles at forty amps and glows red nicely')
    chk('2 fabricated quote refused, nothing logged', rc != 0 and len(rows()) == 0)
    Q = 'The MX400 output stage idles at twenty milliamps according to the builder'
    rc, o = run('sources', 'fetch', 'designer-forum', B + '/ok?kw=MX400', '--quote', Q)
    r = rows(); chk('3 real quote -> FOUND, tool=kit-fetch', rc == 0 and len(r) == 1 and r[0][7] == 'FOUND' and 'tool=kit-fetch' in r[0][8] and 'img_content=2' in r[0][8])
    rc, o = run('sources', 'fetch', 'web', B + '/ua?kw=MX400', '--quote', Q)
    chk('4 403 for default UA recovered by the browser-UA attempt', rc == 0 and 'via=browser-ua' in open(P + '/sources/ev/S002.txt').read())
    rc, o = run('sources', 'fetch', 'patent', B + '/dead?kw=MX400')
    r = rows(); chk('5 always-403 -> rc 2, BLOCKED row, no result', rc == 2 and r[-1][3] == 'BLOCKED' and r[-1][7] == '-' and 'attach' in o)
    rc, o = run('sources', 'fetch', 'bench', B + '/wall?kw=MX400')
    chk('6 login wall -> blocked (rc 2)', rc == 2 and last()[3] == 'BLOCKED')
    rc, o = run('sources', 'fetch', 'datasheet', B + '/tiny?kw=MX400')
    chk('7 tiny page without keyword never becomes NOT_FOUND (treated as blocked)', rc != 0 and last()[3] == 'BLOCKED' and last()[7] == '-')
    rc, o = run('sources', 'fetch', 'datasheet', B + '/big?kw=MX400')
    chk('8 big page without keyword -> NOT_FOUND', rc == 0 and last()[7] == 'NOT_FOUND')
    rc, o = run('sources', 'audit'); sid1 = rows()[0][0] if rows() else 'S001'
    chk('9a audit FAILs the image page without paired browser shot', 'content image' in o and sid1 in o)
    txt = t + '/page.txt'; open(txt, 'w').write(LOREM + FILL)
    fake = t + '/fake.png'; open(fake, 'wb').write(b'\x89PNG\r\n\x1a\n' + b'0' * 900)
    rc, o = run('sources', 'attach', 'designer-forum', B + '/ok?kw=MX400', '--text', txt, '--shot', fake, '--quote', Q)
    chk('9b 1 KB fake screenshot refused', rc != 0 and 'screenshot' in o)
    real = t + '/real.png'; open(real, 'wb').write(png(320, 320))
    rc, o = run('sources', 'attach', 'designer-forum', B + '/ok?kw=MX400', '--text', txt, '--shot', real, '--quote', Q)
    chk('9c real PNG + quote attach accepted', rc == 0)
    rc, o = run('sources', 'audit'); chk('9d audit no longer flags the image page', 'content image' not in o)
    rc, o = run('sources', 'fetch', 'bench', B + '/ok2?kw=MX400', '--quote', Q)
    chk('9e kit downloads the content image itself (saved 1/1, # img: line, file on disk)', rc == 0 and 'saved 1/1' in o and '# img: ' in open(P + '/sources/ev/' + last()[0] + '.txt').read())
    rc, o = run('sources', 'audit'); chk('9f audit accepts the page whose images the kit saved (no attach needed)', last()[0] + '): page has' not in o)
    short = t + '/short.txt'; open(short, 'w').write('Thread title Quad Tape thing. ' + 'Hank says the hum is 50Hz on channel two and four of his quad build. ' * 14)
    rc, o = run('sources', 'attach', 'build-thread', B + '/q1?kw=MX400', '--text', short)
    chk('9h short browser page, no keyword, no quote -> NOT_FOUND refused', rc != 0 and 'NOT_FOUND needs --quote' in o)
    rc, o = run('sources', 'attach', 'build-thread', B + '/q1?kw=MX400', '--text', short, '--quote', 'Hank says the hum is 50Hz on channel two and four')
    chk('9i same page with a verbatim quote -> NOT_FOUND accepted and audit clean for it', rc == 0 and last()[7] == 'NOT_FOUND' and (last()[0] + '): NOT_FOUND') not in run('sources', 'audit')[1])
    rc, o = run('sources', 'fetch', 'web', B + '/short?kw=MX400', '--quote', 'Testing your TS500 MX400 table 1kHz 0.4VAC')
    chk('9g short legit page with a LOGIN nav link is NOT treated as a wall', rc == 0 and last()[7] == 'FOUND')
    rc, o = run('sources', 'log', 'build-thread', B + '/ok?kw=MX400', '--evidence', txt, '--result', 'FOUND')
    rc, o = run('sources', 'audit'); chk('10a pasted text (tool=manual) refused by audit', 'tool=manual' in o)
    sidm = [x for x in rows() if 'tool=manual' in x[8]][0][0]
    open(P + '/DECISIONS.md', 'a').write(f'\n- ACCEPT_SRC {sidm}: thread read in full by Thang on 07/12, text pasted by hand\n')
    rc, o = run('sources', 'audit'); chk('10b ACCEPT_SRC with reason releases it', f'({sidm}): tool=manual' not in o)
    ev = P + '/sources/ev/S002.txt'; s = open(ev).read(); open(ev, 'w').write(s.replace('twenty milliamps', 'forty milliamps', 1) if 'twenty milliamps' in s else s + 'x')
    rc, o = run('sources', 'audit'); chk('11 evidence body edited after capture -> audit FAIL', ('sha mismatch' in o or 'body_sha' in o) and 'S002' in o)
    lp = P + '/sources/search_log.tsv'; L = open(lp).read().splitlines()
    open(lp, 'a').write('S099\tweb\thttps://x.example/q?MX400\tOPENED\t2026-12-07\tsources/ev/S003.txt\t' + 'ab' * 32 + '\tFOUND\ttool=WebFetch(condensed)\n')
    rc, o = run('sources', 'audit'); chk('12 legacy tool=WebFetch row -> audit FAIL (tool=webfetch)', 'S099' in o and 'tool=webfetch' in o.lower())
except Exception as e:
    fails.append('crash: %r' % (e,))
print('FAIL: ' + ', '.join(fails) if fails else 'PASS test_sources_fetch (%d checks)' % 26); sys.exit(1 if fails else 0)
