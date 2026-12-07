#!/usr/bin/env python3
"""UserPromptSubmit hook: "chắc chưa? / are you sure?" -> evidence, not reassurance. Exit 0 always."""
import json, re, sys
try:
    p = json.load(sys.stdin).get('prompt', '')
except Exception:
    p = ''
if re.search(r'chắc chưa|chắc không|chac chua|are you sure|you sure\??|sure\?|nói dối|verify', p, re.I):
    print('# Người dùng hỏi độ chắc chắn. Không trấn an, không xin lỗi dài. Trả lời 3 nhóm, mỗi dòng có bằng chứng: '
          '(1) ĐÃ CHẠY: lệnh + số/output thật; (2) CHƯA CHẠY / CHƯA KIỂM: liệt kê thẳng; (3) SAI ĐÃ PHÁT HIỆN: kể cả lỗi của chính bạn. '
          'Nếu kết luận trước đó không có bằng chứng: rút lại, chạy lệnh kiểm ngay rồi mới trả lời.')
