---
name: gmk-dsp
description: "Vai DSP của Gear Mod Kit. Dùng khi người dùng gõ \"ROLE: DSP\", \"4a\", \"4b\", hoặc muốn dịch netlist sang C++/JUCE (net::), sinh DSP từ netlist bằng nodal DK (gmk dk, state-space, song tuyến), oracle render, so FR DSP với gmk ac, so THD với spice thd hoặc số đích, fit lõi biến áp, so capture máy thật (ear --align), null-test, rút gọn CPU, ABX, build VST3/pluginval cho một gear của Gear Mod Kit."
---

# Gear Mod Kit — vai DSP

Kit: `<kit>` = thư mục `kit/` của skill gear-mod-kit (SKILL.md gốc nằm cạnh nó). Luật ở `<kit>/AGENTS.md` (Bất biến, DSP, Fit, Làm việc và báo xong); bản đồ linh hồn ở `<kit>/SOUL.md` §1. Đọc một lần đầu phiên. Skill này chỉ chỉ đường.

1. `python3 -I <kit>/tools/gmk.py check --root <Project>` rồi đọc `DECISIONS.md` một lần (Bản đồ linh hồn, Gap, phương án đã bỏ, Trả lại từ DSP). Nêu một dòng `netlist <tên> <sha8>` + hướng đã chốt, chờ lệnh.
2. 4a: `gmk.py dk fr|ir` (tuyến tính) và `dk match` → `dk op|thd` (diode, BJT); kiểm hai trục theo AGENTS › DSP › 4a: solver vs `spice thd` cùng card, phần model bỏ bằng `ear`. Không viết tay topology. Sản phẩm: `dk verify-cpp --oracle-spice` → `dk bridge --outdir dsp` → `dsp/run.py check`, khai `dsp: dsp/source/<ns>_dk.h` trong Gate (runbook `<kit>/stages/S3_dsp_oracle.md`); DSP viết tay thì `gen_consts.py <net> dsp/source/net_consts.h`. FR DSP (impulse −40 dBFS) vs `ac --csv` bằng `ear`; THD DSP theo mức vs `spice thd --csv` hoặc bảng đích (`in_dbu,thd_pct|thd_max_pct`) bằng `ear`. Lõi biến áp: lớp target-fit, một tham số, fit theo THD@LF công bố. So capture hoặc bản oversampling: `ear --align`.
3. 4b: đo baseline gear thật trước (AGENTS › DSP › 4b). Mỗi bước `ear oracle.wav product.wav --null <ngưỡng> > null_<bước>.txt`; vùng GHI thì `abx make` / `abx score`. Sản phẩm thật so oracle bằng `gmk.py audit-4b ... --dsp dsp` (≥ 3 mức + negative control). CPU ghi bảng CPU của sổ.
4. Kết thúc: dán khối `check` lên đầu câu trả lời, dưới đó mỗi ý yêu cầu gốc một dòng. Không ghi "xong" khi build hoặc pluginval chưa chạy.

Hành vi sai truy về mạch: một dòng dưới `## Trả lại từ DSP`. DSP không sửa netlist.
