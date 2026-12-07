#!/usr/bin/env python3
"""Stop hook: files changed but STATE.md not updated -> ask once to record state (never loops). Exit 0 otherwise."""
import json, os, subprocess, sys
try:
    d = json.load(sys.stdin)
except Exception:
    d = {}
if d.get('stop_hook_active'): sys.exit(0)
def git(*a):
    try: r = subprocess.run(['git', *a], capture_output=True, text=True, timeout=5); return r.stdout if r.returncode == 0 else ''
    except Exception: return ''
root = git('rev-parse', '--show-toplevel').strip()
if not root or not os.path.isfile(os.path.join(root, 'STATE.md')): sys.exit(0)
ch = [l[3:].strip() for l in git('-C', root, 'status', '--short').splitlines()]
if ch and 'STATE.md' not in ch:
    print(json.dumps({'decision': 'block', 'reason': f'{len(ch)} file đổi nhưng STATE.md chưa cập nhật: ghi tiến độ + bằng chứng + "Tiếp theo" vào STATE.md (và commit nếu repo có remote), rồi mới kết thúc.'}))
