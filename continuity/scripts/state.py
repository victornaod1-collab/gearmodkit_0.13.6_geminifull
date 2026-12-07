#!/usr/bin/env python3
"""SessionStart hook: print the nearest STATE.md (cwd up to the git root) and the git state. Silent when there is none.
Read-only, no network, never fails the session (exit 0)."""
import os, subprocess

MAX_LINES = 150
CONTRACT = ('# HỢP ĐỒNG LÀM VIỆC: trả lời ngắn, kết luận trước | chỉ làm mục "Tiếp theo", việc mới → thêm dòng [ ] | '
            'PASS/xong chỉ khi đã chạy lệnh kiểm và dán số | sửa lỗi → test phải FAIL trên code cũ | không sửa test/tiêu chí cho xanh | '
            'lọc output (tail/grep) | xong mục → cập nhật STATE.md + commit')


def git(root, *a):
    try:
        r = subprocess.run(['git', '-C', root, *a], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def main():
    out = []
    try:
        root = git(os.getcwd(), 'rev-parse', '--show-toplevel') or os.getcwd()
        d = os.getcwd()
        while True:
            p = os.path.join(d, 'STATE.md')
            if os.path.isfile(p):
                lines = open(p, encoding='utf8', errors='replace').read().splitlines()
                out.append(f'# STATE.md ({p}) — trạng thái thật của việc đang làm; tin file này hơn tóm tắt chat')
                out += lines[:MAX_LINES] + ([f'... ({len(lines) - MAX_LINES} dòng nữa: đọc file)'] if len(lines) > MAX_LINES else [])
                break
            if os.path.abspath(d) == os.path.abspath(root) or os.path.dirname(d) == d: break
            d = os.path.dirname(d)
        br = git(root, 'branch', '--show-current')
        if out and br:
            out.append(f'# git {br} | ' + ' | '.join(git(root, 'log', '--oneline', '-3').splitlines()))
            dirty = git(root, 'status', '--short').splitlines()
            if dirty: out.append(f'# chưa commit ({len(dirty)}): ' + ' '.join(l[3:] for l in dirty[:15]) + (' …' if len(dirty) > 15 else ''))
    except Exception as e:
        out = [f'# continuity: không đọc được trạng thái ({type(e).__name__})']
    if out:
        out.append(CONTRACT)
        print('\n'.join(out))


if __name__ == '__main__':
    main()
