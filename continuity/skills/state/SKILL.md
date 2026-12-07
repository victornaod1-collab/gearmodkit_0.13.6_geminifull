---
name: state
description: Giữ trạng thái việc nhiều bước trong file STATE.md thay vì trong chat, để session mới hoặc sau compact làm tiếp đúng chỗ. Dùng khi việc kéo dài hơn một lượt, khi người dùng nói "làm tiếp", "tiếp tục", "đang tới đâu", "còn gì", mở session mới, hoặc ngay sau compact.
---

# STATE.md — trí nhớ nằm trong file

Hook của plugin in `STATE.md` (gần thư mục làm việc nhất, tới gốc git) lúc mở session và sau mỗi lần compact. Không thấy: tự đọc.

## Khi nào tạo
Việc dự kiến quá một lượt, hoặc người dùng chốt mục tiêu/quyết định cần nhớ. Một file ở gốc repo (hoặc thư mục dự án). Không tạo cho việc một lượt.

## Nội dung (ngắn, ≤ 150 dòng)
1. **Mục tiêu** — lời người dùng, nguyên văn ngắn.
2. **Đã chốt** — quyết định người dùng đã duyệt (không bàn lại) và điều cấm.
3. **Checklist** — `| việc | xong khi (lệnh kiểm) | [ ] / [~] / [x] + bằng chứng |`.
4. **Tiếp theo** — đúng một dòng.

## Vòng làm
Đọc STATE.md → làm mục "Tiếp theo" → kiểm bằng lệnh đã ghi → cập nhật dòng đó + "Tiếp theo" → commit (STATE.md cùng commit với thay đổi). Phát hiện việc mới: thêm dòng `[ ]`, không làm luôn.

## Cấm
Tin tóm tắt chat hơn STATE.md; làm lại mục `[x]`; đánh `[x]` không có bằng chứng; mở rộng phạm vi ngoài "Mục tiêu" khi người dùng chưa duyệt; kết thúc lượt khi thay đổi chưa commit mà STATE.md chưa cập nhật.
