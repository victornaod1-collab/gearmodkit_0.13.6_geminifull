# HANDOFF — Gear Mod Kit 0.13.5 (chỉ dành cho bảo trì/phát triển bộ kit)

> Luật làm gear (`HW`, `DSP`, `Gate`, 4 lớp Oracle, `ANTI_SYCOPHANCY`) nằm duy nhất ở `kit/AGENTS.md` — không lặp lại ở đây. Người dùng bộ kit để làm gear mới bắt đầu từ `SKILL.md` → `kit/AGENTS.md` → `skills/gmk-*/SKILL.md`.

## 1. Hiện trạng kiểm chứng nặng (`0.13.5`, ngspice-42, g++ 13 -std=c++17)
- `python3 -I kit/tools/gmk.py selftest`: **PASS** (`rc=0`, 205 dòng PASS trên slim (rc=0, 0 NOT RUN; full chỉ lệch 1 dòng `L18 continuity skill copy` do slim loại `continuity/`), đo 07/12, gồm `selftest_v135`: lỗi B1–B10 trên tầng BJT có bias thật + negative control, curve-check `--max-err 10` mọi CSV kit, `check --release`). Chỉ chạy lại khi sửa `kit/tools/*.py` hoặc `gmk_dk_runtime.h`.
- `python3 -I kit/tools/gmk.py check --root fixtures/demo`: **PASS** (`MANIFEST ok`, `145 constants checked, 0 shadow, 0 mismatch`).
- `python3 -I kit/tools/gmk.py sources check --root kit/tools`: **PASS** (`35 entries`, `42/42` model trong `audio_std.lib` sạch lỗi provenance).
- `python3 -I VDL_COMP_DSP_Base_1_0_4/run.py check`: **PASS** (`5/5`, `FILES_SHA256.json` đồng bộ).
- `VDL_COMP_DSP_Base_1_0_4/tests/diagnostics_check.py`: **PASS** (`rc=0`; cần `/tmp` có quyền `exec`).

## 1b. Checklist phát hành 1.0 — nghiệm thu bằng TS500 (`VDLTS500_0_1_6/`), phương án B
Trạng thái nằm ở đây, không ở chat: session mới đọc bảng này, làm mục `[ ]` đầu tiên, đánh `[x]` kèm bằng chứng.
Phương án B: DK toàn mạch = Oracle offline (không cần realtime); sản phẩm = DSP theo khối (như TS500), `audit-4b` bắt khớp Oracle.

| # | Việc | Xong khi (lệnh kiểm) | |
|---|---|---|---|
| K4 | `verify-cpp`/`audit-4b` FAIL rõ khi `--out` câm (switch MUTE, đo 1 chân ngõ vi sai) thay vì in null vô nghĩa | selftest có ca câm → FAIL "no signal" | [x] cũ in `null 0.00 dB`, mới `FAIL no signal`; selftest K4 |
| K5 | `alias@15k` không chia cho cơ bản 15 kHz đã bị mạch lọc mất | selftest mạch LP → alias so với mức ra | [x] clipper+LP: cũ −65.3, mới −89.1 dBc re 1k out; selftest K5 (selftest PASS 169) |
| K3 | C++ vs Python TS500 −101 dB (cond 2e12): tìm nguyên nhân, sửa hoặc gate theo độ khó giải | `dk verify-cpp` TS500 PASS hoặc tiêu chí có căn cứ | [x] lệch = DC 3.2 µV cố định (làm tròn LU, cond 1e11; nút thả nổi không phải nguyên nhân: tie 1 GΩ vẫn −102 dB); tín hiệu −131 dB. verify-cpp tách null tín hiệu (≤ −120 dB) và dc (≤ 1e-4 V): TS500 `--set SW1=MID,SW2=HI,SW3=MID,SW4=MID --in IN_HOT,IN_COLD --out OUT_HOT,OUT_COLD --load ..=10k` → −130.9 dB, dc 3.5e-6 PASS. Hồi quy: selftest K3 (`fixtures/ts500_r2`, LED PROXY, −10 dBu: −123 dB, FAIL trên 9c6153b^ và trên d51be86..HEAD cũ); sàn dư Newton C++ 1e-8 (Z2V4 NBV làm 1e-9 không đạt, 2026-12-06) |
| K1 | SAT base (`VDL_SAT_DSP_Base_1_0_0/`) qua `audit-4b --dsp` | selftest K1 | [x] renderer `tests/render_wav.cpp` + `compiler.py` của base, `measurement=1`, trễ = `vdl::kLatencySamples` (76) đọc từ source, `--vfs-in/--vfs-out` (V/FS; bridge 1/1). Demo −20 dBu null −141 dB PASS, Output +1 dB SỬA. selftest PASS 170 |
| K6 | `spice thd`/`gr` FAIL khi ngspice abort ("Timestep too small") thay vì in số dở | selftest K6 | [x] cũ rc 0 gain −85 dB; mới FAIL (99dc84b); selftest toàn kit 173 PASS (1567af3) |
| T1 | TS500 HW: `Z2V4`, `1N4004` vào `spice/models.lib` có tag; HD1 `_L/_R` (sync_map) theo DECISIONS | `check` PASS, `dk op` hội tụ | [x] 2026-12-06 `VDLTS500_0_1_6/`: `spice/models.lib` (= audio_std + LED GRN/YEL/RED tag PROXY src=ts500_bom_led: BOM chỉ ghi "High efficiency … LED", số part NOT AVAILABLE), `sync_map.tsv` (V+/V− ±15, HD1_L 7.4e-3, HD1_R 1.1 UNVERIFIED), `sources/` (BOM + sha), Gate trong DECISIONS. `gmk.py check --root VDLTS500_0_1_6` `=> PASS`; `dk op` (SW1=MID,SW2=HI,SW3=MID,SW4=MID) `op converged`, cond(G) 2.25e+12. LED thay thẻ (IS 1e-18 N 1 RS 2) → DC 7 node (TP1, M_LEVEL, OUT…) trùng mọi chữ số (chỉ DC; chưa so THD) |
| T2 | TS500 S3: `audit-diff` dk vs ngspice; Oracle DK toàn mạch offline | `audit-diff` PASS | [x] 07/12 `tests/audit_diff_TS500.txt`: 1A 0 FAIL (2 nút INDETERMINATE), 1C gain 0,000 dB, hài ≤ 0,13 dB; 1B bỏ qua (phi tuyến) | |
| T3 | TS500 S4: `audit-4b --dsp` sản phẩm 0.1.6 vs Oracle ≥ 3 mức + negative control; lệch → ghi lý do (target-fit) hoặc sửa | audit-4b PASS/ghi | [x] 07/12 `tests/audit4b_TS500_mode1_r5_dkfix.txt`: −20/−10 BỎ QUA, 0 dBu H4 lệch 0,1 dB so với sàn, Thang bỏ qua (ACCEPT trong DECISIONS); đã đủ bảng CPU D3 @48/96/192 kHz (`tests/cpu_TS500_0_1_6.txt`: 1296,9/1296,0/1295,0 ns/stereo_spl, 6,23%/12,44%/24,86% CPU, Newton 0; L46); `verify-cpp --oracle-spice` PASS theo ngưỡng bảng tai 0,1/1,0 dB (L44); Bảng D2 trong `DECISIONS.md` (L47) | |
| T4 | `check --release` TS500 PASS; TS500 thành fixture golden chạy trong selftest | selftest PASS | [x] 07/12 `check --release` TS500 `=> PASS`; gate chặn evidence SỬA/FAIL trừ ACCEPT (L45, `test_release_verdict.py`); TS500 r2 + l36 chạy trong selftest | |
| U1 | Build VST3 + pluginval + nghe thử | user báo | [ ] Linux VST3 + `pluginval` strictness 10 `SUCCESS` (`evidence/pluginval_ts500_2026-12-07.txt`, L48); slim zip + D4 PASS (L49); chờ Thang nghe thử |

## 2. Định nghĩa "xong" cho một gear thật (v1.0)
Chỉ gọi v1.0 khi **một gear thật** qua `S0→S5` và đủ bốn điều:
- **D1** `gmk.py check --root <Project>` → `=> PASS`, 0 `SHADOW`.
- **D2** Mỗi model nghe ra mà gear dùng: `curve-check` lệch ≤ 10% ở vùng làm việc, hoặc ghi `UNVERIFIED` + chứng minh dưới ngưỡng bằng `ear`.
- **D3** 4b: bảng CPU gear thật (`ns/spl`, vòng Newton TB/tối đa, % CPU @48/96/192k, trong ngân sách người dùng chốt) + `audit-4b` trên **bản sản phẩm thật** ≥ 3 mức PASS + một negative control FAIL.
- **D4** Một thread riêng chỉ đọc file, chạy lại D1–D3 từ zip + `DECISIONS.md`.

## 3. Việc bảo trì kit còn mở
| # | Việc & Hiện trạng | Xong khi |
|---|---|---|
| 1 | **Baseline CPU gear cỡ thật (`ts500_r2`):** chạy `dk verify-cpp` + profile trên `ts500_r2` để có số liệu thực tế thay vì chỉ mạch thử nhỏ. | Có bảng CPU trong `DECISIONS.md` |
| 2 | **Một gear thật trọn vòng `S0→S5` (WP7):** áp bộ kit lên một Project gear hoàn chỉnh (đủ D1–D4, build VST3 + `pluginval`). | Đạt D1–D4 |
| 3 | **Các model `UNVERIFIED` còn lại trong `audio_std.lib`:** `9/9` BJT (`curve-check --max-err 10` cả `Ic` & `hFE`), `VTL5C3` (`R_MIN`) và `2N5461` đã xử lý; các con `UNVERIFIED` khác (`1N4148`, `1N5817`, `BAT54`, `2N4416`, `2N5114`, `2N5484`) chỉ cần PDF/refit khi gear thật dùng tới. | Theo nhu cầu gear |
| 4 | **Nối điều khiển plugin ↔ mạch (S4):** bridge đã có pot đúng vị trí `--set` (`setPot`; reset giải lại DC theo pot), `grDb()` = suy giảm gain theo mức, mức 1.0 FS = 1 V; `audit-4b --dsp` kiểm sản phẩm qua `Engine`. `Block`/`Params.h` của VDL base vẫn là 8 tham số comp demo: `ModelTargets` (threshold…knee) không tác dụng lên mạch cho tới khi S4 ánh xạ knob → `setPot`. | Gear comp/preamp đầu tiên qua S4 |

## 4. Quy tắc cho người sửa kit
- Sửa tool: đổi version ở `kit/VERSION`, `README.md`, `SKILL.md`, `.claude-plugin/plugin.json`, `kit/AGENTS.md`, `docs/HANDOFF.md` → chạy `gmk.py selftest` → chạy `gmk.py version --write` cập nhật `kit/MANIFEST`.
- Mỗi lỗi tái hiện được phải kèm test hồi quy trong `selftest`.
