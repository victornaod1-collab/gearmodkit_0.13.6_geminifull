---
name: gmk-gate
description: Dựng Project Gear Mod Kit cho một gear mới, chạy gmk check / lock / selftest, đọc lỗi gate (SHADOW, UNREADABLE, AMBIGUOUS, netlist changed after lock, file bằng chứng thiếu), chuyển Project cũ sang v0.5, hoặc sửa tool của kit. Dùng khi người dùng nhắc gmk check, gate, lock, DECISIONS, sync_map, migrate, hay hỏi vì sao check FAIL.
---

# Gear Mod Kit — Project và gate

Kit: `<kit>` = thư mục `kit/` của skill gear-mod-kit (SKILL.md gốc nằm cạnh nó). Lệnh và cách đọc từng dòng gate: `<kit>/README.md`. Chạy tool bằng `python3 -I`.

- Gear mới: `python3 -I <kit>/tools/gmk.py init <Project> --name <Tên> --code <Mã4> --comp-base` (README › Dựng Project). Không copy AGENTS hay tool vào Project: nâng kit chỉ là cài bản mới.
- Project cũ (có `AGENTS.md`, `REPORT*.md`, `## Gate` có `netlist:`): theo README › Chuyển Project cũ sang v0.5. `check` vẫn đọc sổ kiểu cũ, nên chỉ chuyển khi tiện.
- Gate FAIL: sửa đúng dòng FAIL theo README, chạy lại `check` một lần. Gate chỉ kiểm thứ máy kiểm được; đừng thêm bước tay để "cho chắc".
- Sửa tool: README › "Sửa tool" (đổi version ở 6 chỗ → `selftest` → `version --write`), rồi đóng gói lại. Đọc `docs/HANDOFF.md` trước để không chạy lại việc nặng.
