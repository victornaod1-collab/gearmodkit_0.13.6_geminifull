---
name: gear-mod-kit
description: Dựng và kiểm chứng mô hình DSP analog-modeling (C++/JUCE/VST3) từ netlist gear thật — netlist → ngspice + nodal DK → C++, gate máy kiểm (gmk.py check/lock/audit-diff/curve-check/audit-4b/dk bridge). Dùng khi làm white/grey-box emulation, mod mạch donor, kiểm model linh kiện, rút gọn CPU, hoặc người dùng nhắc gmk, gate, Gear Mod Kit, VDL, ROLE: HW, ROLE: DSP.
---

# Gear Mod Kit 0.13.5

Mục tiêu: DSP nghe giống gear đích nhất, mọi con số có nguồn, chỉ dùng DSP trick khi null test dưới ngưỡng tai. Ưu tiên: nghe được → CPU → khớp số.

## Vào việc (thứ tự cố định)
1. Đọc `kit/AGENTS.md` (luật & 4 lớp Oracle). Không đọc cả chat; chỉ đọc `docs/HANDOFF.md` khi bảo trì/sửa tool của chính bộ kit.
2. Chọn vai theo dòng mở chat của người dùng: `ROLE: HW` → `skills/gmk-hw/SKILL.md`; `ROLE: DSP` → `skills/gmk-dsp/SKILL.md`; Project / gate / lỗi `check` → `skills/gmk-gate/SKILL.md`. Runbook từng stage: `kit/stages/S0..S5.md`; tra cứu cờ CLI: `kit/README.md`.
3. Tool: `python3 -I <thư mục skill này>/kit/tools/gmk.py <lệnh>` (`<kit>` trong tài liệu = `<thư mục skill này>/kit`). Cần numpy, scipy, ngspice (`apt-get install ngspice`), g++. Chạy từ cwd sạch, trên bản copy.
4. Trạng thái nằm trong file: người dùng gửi lại `DECISIONS.md` (hoặc Project) mỗi thread mới. Thread chỉ báo "xong" khi đã cập nhật `DECISIONS.md` và dán khối `gmk.py check --root <Project>`; việc không chạy được ghi `NOT RUN`.

## Không làm
Không tự điền `.model`/trị số từ trí nhớ; không chạy `selftest` (~2 phút) khi chưa sửa `kit/tools/*.py` hay `gmk_dk_runtime.h`; không copy tool hay AGENTS vào Project; không nói "xong/khớp" khi chưa có output lệnh.
