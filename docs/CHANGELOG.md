# CHANGELOG (đã tách khỏi HANDOFF; chi tiết 0.10–0.13.5)

> Lưu ý 0.13.1: mọi chỗ ghi "31/31 VERIFIED" bên dưới nghĩa là đạt spec datasheet tại điểm đo, không phải khớp đường cong (xem `HANDOFF.md` §2).

## 0.13.5 + L43 (07/12, chưa phát hành)
- L50 `sources fetch|attach` + audit theo công cụ: kit tự tải trang (direct → UA trình duyệt → Wayback), tự quyết FOUND/NOT_FOUND, FOUND cần câu trích nguyên văn trong trang, 403/wall → BLOCKED rồi `attach` từ browser (text + ảnh thật); `sources audit` từ chối `tool=WebFetch|WebSearch|manual` (escape `ACCEPT_SRC S0nn: lý do` trong DECISIONS.md), kiểm body_sha, trang có ảnh nội dung ở class forum/build/bench cần `attach --shot`. Test `kit/tests/test_sources_fetch.py` (21 kiểm, sập trên gmk.py cũ).
- L45 `check --release` chặn evidence audit4b*/verify_cpp* có verdict SỬA/FAIL trừ khi DECISIONS.md có `ACCEPT <file>: <lý do>`; `selftest` FAIL (không còn bỏ qua) khi thiếu file test (#102); dựng lại test_reg_adj (L28), test_audit_indeterminate (L29), test_opamp_slew (L33), test_sources_plan (K-A.9), thêm test_release_verdict (L45).
- L43 zener breakdown chỉ chiều ngược: `dk.py` Devices.eval, `gmk_dk_runtime.h` (`vv[k] < 0`), deck ngspice (nguồn B `max(V,0)` thay diode D_R; RS nối tiếp). Z2V4 @+0,2 V: 6,01e-7 A → <1e-9 A. Test `test_zener_forward_leak.py` (FAIL cũ / PASS mới), `test_zener_knee.py` cập nhật. audit-4b TS500: −20/−10 dBu BỎ QUA; 0 dBu còn H4 SỬA (chưa chứng minh). models.lib giữ nguyên.

## 0.13.5 — audit đóng băng (mỗi lỗi tái hiện bằng máy trên 0.13.4, có test trong `selftest_v135`)
- B1 `audit-4b` cho PASS sản phẩm lệch gain (+6 dB, −20 dB): `ear --align` bù gain không chấm. Thêm `ear --abs-gain` (ngưỡng tai gain 0.1/0.5 dB), `audit-4b` dùng nó.
- B2 `dk bridge` + mạch có bias: `dsp/run.py check` FAIL vì silence đòi bit-exact 0, DK dư ~3e-10 V (−190 dBFS). `core_check.cpp` dưới `GMK_DK_BRIDGE` nhận |x| ≤ 1e-6 (−120 dBFS); DC thật ở `--out` vẫn FAIL.
- B3 `check` không bắt `_dk.h` cũ khi `.model`/`sync_map` đổi: header ghi `// gmk dk inputs` (sha256 models + map, đường dẫn tương đối header), `check_sync` kiểm; header cũ không có dòng này = STALE.
- B4 `dk verify-cpp --outdir` tương đối (đúng lệnh S3) crash: `outdir` → abspath.
- B5 `--oracle-spice` luôn crash (IndexError) và lệch bậc hài một bậc; không ảnh hưởng PASS/FAIL. Sửa chỉ số, cùng cửa sổ chu kỳ 11–15 với `spice thd`, thành gate: gain ≤ 0.05 dB, mỗi H2..H7 ≤ 0.2 dB hoặc phần dư ≤ −70 dBc. Negative control: `IRB/RBM` (dk bỏ) → FAIL.
- B6 Project vừa `init` → `check` 7 dòng `FAIL map` giả (chú thích trong dòng `map:`). Template tách chú thích; parser bỏ ` (…)` cuối dòng Gate.
- B7 `grDb()` của bridge = insertion loss (chia áp 10k/10k báo 6.02 dB mọi mức). Nay = gain tín hiệu nhỏ @1 kHz tuyến tính hoá tại điểm làm việc (`Model::gainAt`, khớp `dk thd` −40 dBu 0.01 dB) − RMS ra/vào; test tautology `grDb>=0` thay bằng tone nhỏ → |GR| ≤ 0.1 dB.
- B8 `dk emit`/`bridge`/`verify-cpp` chạy mọi pot ở 0.5, bỏ vị trí `--set`/`--config` (verify-cpp `P1=0.1` null +12 dB FAIL; bridge −6.04 thay vì −20.01 dB). `Config.pot0` mang vị trí cấu hình; `prepare(.., nullptr)` và bridge dùng nó.
- B9 `resetToDC()` sau `setPots` trả về điểm làm việc DC của vị trí pot cũ: pot bias (CE, P1 0.5→0.2) bụp 1.46 V mỗi lần reset. `setPots` đánh dấu, `resetToDC` giải lại `dc()` (không cấp phát); bridge `reset()` cập nhật tham chiếu GR.
- B10 `audit-4b` trên sản phẩm thật (lần đầu có): (a) S4 không có công cụ render sản phẩm → `--dsp <dsp>` render qua `Engine` của VDL base (`diagnostics.Probe`: `Params.h`, oversampling, Block), bù đúng `latencySamples`; (b) `--align` trên sin nhầm trễ ±T/2 (null +6 dB) → `ear --lag N`; (c) Oracle 4a chạy ở fs không oversample, tự alias → Oracle 8x + `resample_poly` (8x vs 16x ≤ −99 dB); (d) dòng FR từ sin lấy tỉ số harmonic nhỏ làm FR (2.2 dB giả) → `ear --no-fr`, harmonic chấm bằng `--thd`. Tầng CE bridge: null −118/−75/−64 dB @ −20/0/+10 dBu PASS; Output +1 dB và Drive +6/Output −6 FAIL.
- S5 `check --release` đòi file bằng chứng bước 3 (verify_cpp*, audit4b*, cpu*, pluginval* nếu có .vst3) được block cuối trích, không rỗng. Selftest S5 FAIL trên code cũ (rc 0 → FAIL).
- K6 `spice thd`/`gr`: ngspice abort ("Timestep too small") vẫn ghi dữ liệu dở → kit in số rác rc 0 (zener Z2V4, −10 dBu, ppc 2048: gain −85 dB). Nay `ng_tran` FAIL khi log abort hoặc dữ liệu dừng trước t_tot. Selftest K6 + NBV (zener clamp dk vs spice ≤0.05 dB ở 0/+10 dBu).
- Dọn: Gate template điền sẵn `map/lib/sources`, `dsp:` → `dsp/source/` (bỏ `Source/` song song); `init` chép `audio_std.lib` → `spice/models.lib`, `check` tra `src=` ở sổ Project rồi sổ kit; ví dụ `sync_map.tsv` đã comment (dòng `VP … 24` cũ bơm rail giả); `check --release` thêm cấm PLACEHOLDER, thiếu `dsp:`, ô `<…>` block cuối; MANIFEST phủ `models/` + `templates/`; `CHECK_RESULTS.json` thứ tự cố định; 3 số curve-check cũ trong `audio_std.lib` (2N4403, 2N5460, 2N5462) đo lại ngspice-42; selftest chạy curve-check `--max-err 10` trên mọi CSV kit (trừ nhãn khai `> max 10%`); S3 viết lại theo luồng thật; `kit/README.md` đủ lệnh.

## 0.13.4
- Đổi dạng model `OPTO` (`VTL5C3`): thêm `R_MIN=381.56`, `R_ON=618.54`, `GAMMA=1.1922` (khớp `0.00%` tại `dark=10M, 1mA=10k, 10mA=1k, 40mA=500`) trên `dk.py`, `gmk_dk_runtime.h`, `spice_deck`, `dk_emit`.
- `fit_curve.py`: thêm kiểm `hFE` khi CSV BJT có cột `ib_a`, thêm `ISE`/`NE` và cận dưới vật lý (`RB>=0.05`, `RE>=0.005`, `NF>=0.98`, `IKF<=20`) vào `fit_bjt`.
- Số hoá vector lại `2N4401` (`Ic<=6.03%, hFE<=3.50%`), `2N4403` (`Ic<=4.64%, hFE<=4.14%`), áp `BC547B` phương án C (`UNVERIFIED`), refit `BC556B`, `2N3906`, `2N3055`, `2N5087` (`RB` vật lý), `2N5089`, `2N5461` (`<=4.10%`); đồng bộ `manifest.tsv` (`42/42` model sạch lỗi provenance).
- `gmk.py` & `VDL_COMP_DSP_Base_1_0_4`: hỗ trợ subckt 5 chân cho `OPAMP1`, `selftest_v133` chạy trong `cwd` (tránh `/tmp` `noexec`), `--oracle-wav` kiểm `rw == fs_eff` và chấm `null <= -60 dB`, thêm `Block::reset()`/`Runtime::reset()`/`CompModel::reset()` và cập nhật `FILES_SHA256.json`.

## 0.13.3
- Hạ tag VERIFIED -> UNVERIFIED cho model có curve-check max > 10% (và 1N914 cùng card 1N4148). Trị số .model không đổi.
- Sửa lỗi audit (đã tái hiện): subckt op-amp đơn trên package kép; resetToDC OPTO/CORE; DC OPTO tự nhất quán; zero pivot; dk emit POT preset; BUSSED_RN trong spice; --oracle-wav; audit-diff bỏ sót node / PASS giả; fit_curve jfet --pol P và PASS giả; check_sync STALE; bom-diff không cột board; 12AU7 KG1; src 2N5462; comment số đo cũ trong audio_std.lib.

## 0.13.2 (chỉ tài liệu + đóng gói; `kit/tools/*.py` không đổi)
- Một cửa vào: `SKILL.md` (+ `plugin.json`). Bỏ `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` trùng ở gốc; `fixtures/README.txt` → `README.md`.
- `kit/AGENTS.md` viết lại (khôi phục persona HW/DSP, câu "móc mạch", bảng tai đủ cột Sửa, 4b ba bậc, quy tắc thiết kế/SPICE; giữ 4 lớp Oracle và ANTI_SYCOPHANCY của 0.13). Sửa: `audit-4b` mặc định `--null -60` (ngưỡng tai), không phải −120.
- Stages S0, S3, S4, S5, S1: sửa cú pháp `sources init/add/check` (sai ở S0/S5), bỏ luật ">= 6 cột Dây chuyền" (code không kiểm), thêm `audit-diff`, `audit-mutate`, `dk bridge`, `curve-check`, `audit-4b`, baseline CPU. `kit/README.md` bỏ câu rác và luật không còn.
- Skills dùng `<kit>` thay `${CLAUDE_PLUGIN_ROOT}` (chạy được cả khi upload làm skill trong chat). `docs/HANDOFF.md` viết lại: định nghĩa "xong" D1–D4, việc chưa xong gom lại, danh sách gác lại.
- Bảng sự cố → quy tắc (từ AGENTS v0.12.1) chuyển xuống phụ lục cuối file này.

## 1. Mục tiêu & Nguyên tắc bất biến

**Mục tiêu:** Hệ thống white-box modeling chuẩn công nghiệp để biến schematic của *bất kỳ* analog gear nào thành C++ DSP nghe giống hardware nhất có thể — không có chỗ cho AI bịa số, search qua loa, hay mất hàng giờ chỉnh sự khác biệt 0.05 dB không nghe ra.

**Nguyên tắc cốt lõi:**
1. **Một nguồn sự thật:** `netlist/<máy>.net` cho topology và trị số. Lớp mạch DSP chỉ sinh từ netlist (`gen_consts.py`, `gmk.py dk`).
2. **Mọi con số có nguồn:** Không nguồn = gap. Không tự điền `.model` hay trị số từ trí nhớ.
3. **Đáng mới làm, nghe ra mới làm:** Triage bằng `ac --sens` / `spice thd` + `ear` trước khi săn datasheet hay tối ưu CPU (`S4b`).
4. **Luật làm việc của agent:**
   - Minimal work: **KHÔNG đọc lại toàn bộ kit từng dòng** (chỉ mở đúng file/hàm cần sửa); **KHÔNG chạy full `selftest` đầu phiên** (chỉ chạy test riêng của WP đang làm, chạy full `selftest` 1 lần lúc chốt gói nếu cần).
   - Bị hỏi *"chắc chưa?"*: chạy lại lệnh kiểm chứng liên quan; chỉ đổi đáp án khi output lệnh, KCL/KVL hoặc nguồn đã mở chứng minh sai.
   - **Làm từng WP một:** xong 1 WP → self-verify → cập nhật `docs/HANDOFF.md` → `version --write` → đóng gói zip mới để người dùng chuyển chat.
   - Giao tiếp: tiếng Việt ngắn gọn, kết luận trước. Code & comment: 100% tiếng Anh.

---

## 2. Môi trường & Workflow (Gemini Desktop App Windows)

- **Nền tảng:** Gemini app for Windows (không có Connected Folders local; sandbox `bash` chạy trên cloud Linux VM).
- **Mạng trong sandbox:**
  - `github.com` và `raw.githubusercontent.com`: **mở (`200 OK`)** → dùng `curl` / `git` kéo thẳng tài nguyên mở.
  - `ti.com`, `vishay.com`, `mouser.com`, `alldatasheet.com`, `archive.org`: **bị chặn `curl` (`000`)** → dùng `google:search` trước; nếu thiếu bảng số/đồ thị thì dùng `web_browser_agent` (đã bật `Always allow`) mở tab đọc trực tiếp hoặc lấy link PDF cho người dùng tải về kéo thả vào chat để `gmk.py sources add` hash `VERIFIED`.
  - `ngspice`: mỗi phiên mới cần cài lại nếu chạy `spice`/`dk`: `apt-get update && apt-get install -y ngspice`.

---

## 3. Hiện trạng đã xong (`v0.13.0` — KHÔNG làm lại)

- **Hoàn thiện `v0.13.0`:** Thêm `PENTODE` (`6V6GT`, kind 9) & `CORE HYST` (`*_HYST`, hysteresis 1-pole), rút gọn `kit/AGENTS.md` (~50 dòng thực chất), thêm `selftest_v120()` kiểm toàn bộ tính năng mới + đồng bộ phiên bản tự động.

- **Đòn bẩy Pro-Audio & Bridge (`v0.12.0`):**
  - Thêm `VCA` (`THAT2181`, `6.1 mV/dB`), `OTA` (`LM13700`, `tanh` + `IABC`), `DG412` (`R_ON=25 Ω` theo bitmask `--set U6=1010`) vào `dk.py`, `gmk_dk_runtime.h`, `gmk.py` (`audit-diff` khớp `ngspice` `0.0000 mV` / `0.00–0.01 dBc`, C++ `-Werror` null `-314.32 dB` & `-320.80 dB`).
  - Thêm `THAT2181` & `LM13700` `VERIFIED` vào `kit/models/audio_std.lib` (`34` model) + `sources/manifest.tsv`.
  - Thêm `gmk.py dk bridge` xuất `<ns>_dk.h` + `CompModel.h` vào `VDL_COMP_DSP_Base_1_0_4/source/` (đã kiểm `core_check.cpp`: `new/reset/malloc/RT 5 rates PASS`).

- **Tổng kiểm toán & nâng cấp `v0.11.0`:**
  - Vá toàn bộ bug vòng 1 trong `dk.py`, `gmk_dk_runtime.h` (thêm Zener `BV`/`IBV` + kẹp `pnjlim`, `nv==0`, `LinAlgError`, `_spice_num`, `element_nodes`), `gmk.py` (`spice --in/--out` ground alias, `dk_emit` tên pot như `GAIN` & `RHEOSTAT` `@`, `BUSSED_RN`, `wire-diff` comment `#`/`.`, `bom-diff` `qty` float & `2x`, `--close` pin/SI, `op-compare` node `-`), `check_sync.py` (`OHM`, `10'000`, east-const, `uint32_t`, `/* */` trước marker), `audit_netlist.py` (board prefix `-`).
  - Thêm 4 lớp đối chiếu Oracle độc lập & tự động hóa: `gmk.py init [--comp-base]` (tích hợp `VDL_COMP_DSP_Base_1_0_4` + `gmk_dk_runtime.h`), `gmk.py audit-diff` (`dk` vs `ngspice` OP/FR/THD), `gmk.py audit-mutate` (20 ca Mutation Testing), `gmk.py curve-check` & `fit_curve.py` (`diode`, `zener`, `bjt`, `jfet`, `triode`, `--verify-spice`), `dk verify-cpp --oracle-spice / --oracle-wav`.
  - Bỏ kiểm đếm dấu `;` hình thức trong `gmk.py check`; bổ sung `12AX7` (0.00% err vs RCA RC-19) và `VTL5C3` (PerkinElmer p.1) vào `kit/models/audio_std.lib` + `kit/tools/sources/manifest.tsv`.
- **Nền tảng & Sửa lỗi (`v0.10.2`):** Sửa `selftest` đếm `NOT RUN` (exit 1 nếu thiếu tool), `fixtures()` + `check_sync.si` đọc số mũ (`2e0`), `dk.parse_models` chuẩn SPICE (`1M=1e-3`, `1meg=1e6`, `4p=4e-12`), sửa thứ tự "Sửa tool" (`VERSION` + `AGENTS.md` → `selftest` → `version --write`), dọn `/tmp`, kiểm tham số (`--outdir`, `next(..., None)`, `--param *_SAT`, `ac/dk --f x:y:1`), thay `eval()` trong `check_sync.py` bằng parser số học an toàn, dọn biến thừa ở `gmk_dk_runtime.h` & `tools/*.py`, thêm `selftest_v102`.
- **WP1 — Sổ nguồn & Thư viện `.lib` (`v0.10.3` → `v0.10.4`):**
  - `kit/templates/sources_manifest.tsv` + `gmk.py sources init|add|check` + `- sources:` trong `kit/templates/DECISIONS.md`.
  - `gmk.py check` kiểm chứng manifest (file tồn tại, SHA256 khớp), `src=<id>` trong `lib:` (`VERIFIED` bắt buộc `kind=file` + có `page`, `url` tối đa `UNVERIFIED`), và bảng `## Gap` mở phải có `>= 6` mục ở cột `Dây chuyền`.
  - `kit/models/audio_std.lib`: 31 model/subckt audio chuẩn (5 diode, 13 BJT, 10 JFET, `OPA2134` kèm tag cho `DX`/`JX`); đã nâng **31/31 mục** (toàn bộ 5 diode, 13 BJT, 10 JFET, `OPA2134` + `DX`/`JX`) lên `VERIFIED` theo 21 datasheet PDF hãng + TI `sbom042.zip` trong `kit/tools/sources/manifest.tsv` (`sources/*.pdf`/`*.zip` không đóng gói vào zip theo luật bản quyền WP1); 6 JFET lệch spec (`2N5484–2N5486`, `2N5460–2N5462`) đã được fit lại bằng `fit_curve.py` theo datasheet Central Semi / Onsemi và kiểm `IDSS`/`gfs`/`VGS(off)` trong `ngspice`; toàn bộ 31 tag đều có `range="..."` ghi rõ dải dòng/áp đã đo qua nhiều điểm làm việc; `gmk.py sources add` cập nhật theo `id` (không trùng dòng); đã kiểm `dk.parse_models` (30 model) + `gmk.py check` PASS.
  - `kit/tools/fit_curve.py`: fit diode (`IS, N, RS`), JFET (`VTO, BETA, LAMBDA`), triode Koren từ CSV ra `.MODEL` kèm nhãn nguồn.
  - `selftest_wp1` (7 bài): PASS.
- **WP2 — Đối chiếu BOM, Wire & Operating Point (`v0.10.5`):**
  - `gmk.py bom-diff <net> <bom.csv> [--board B] [--ignore REF,...] [--allow SPEC,...]`: đối chiếu ref/trị số (kể cả tương đương SI `1k2=1.2K`, `100n=0.1uF`)/trạng thái `fitted` & `source_NC`/gang switch giữa netlist và `BOM.csv`.
  - `gmk.py wire-diff <net> <groups.txt> [--board B] [--pins PINS.csv] [--modes MODES.tsv]`: đối chiếu nhóm dây, open throw (`/`), unshown (`?`), `PINS.csv` và bảng công tắc cơ `MODES.tsv`.
  - `gmk.py op-compare <net> <tp.tsv> [--mode dk|spice] [--tol 0.1] [--rel 0.0]`: so điểm tĩnh DC (`dk op` cho cả mạch tuyến tính & phi tuyến, hoặc `spice op`) với bảng test point schematic.
  - `selftest_wp2` (9 bài, gồm `--modes` và tương đương SI), `wire-diff --pins --modes` / `bom-diff` trên `fixtures/ts500_golden/` (134 nhóm, 629 chân, 12 mode) và `op-compare` (`dk`/`spice`) trên BJT `2N3904`: PASS.

---

- **WP4 — Mở rộng DK cho JFET, Triode (Koren) & Op-amp rail/clipping (`v0.10.6`):**
  - `kit/tools/dk.py` + `kit/templates/gmk_dk_runtime.h` + `kit/tools/gmk.py` (`dk_setup`, `dk match`, `dk emit`, `spice_deck`):
    - **JFET (`NJF`/`PJF`, kind 3):** Shichman-Hodges Level 1 (`VTO, BETA, LAMBDA, IS, N, RD, RS`) với `pnjlim` 2 cổng (`vgs, vgd`) và Jacobian giải tích kiểm SymPy + sai phân hữu hạn.
    - **Triode Koren (`TRIODE`/`V`/`TUBE`, kind 4):** `MU, EX, KG1, KP, KVB` (+ tùy chọn `ISG, NG` dẫn lưới) với công thức ổn định số và Jacobian giải tích.
    - **Op-amp rail/clipping (`OPAMP`, kind 5):** tự nhận rail `V+`/`V-` trong `sync_map.tsv` (hoặc `.MODEL ... OPAMP (A0, GBW, VHR)`), bão hòa `tanh` trên nhánh cực đơn + bộ chống nhảy qua vùng tuyến tính trong `limit()`.
    - Sửa lỗi đăng ký node `vsrc` trước khi tính `N` trong `dk.build` (tránh đè chỉ số khi rail chỉ có mặt trong `vsrc`).
  - `selftest_wp4` (9 bài: sai phân hữu hạn Jacobian, `dk thd` vs `spice thd` và C++ `-Werror` null trên `2N5484` `-240.1 dB`, `2N5460` `-241.5 dB`, `12AX7` `-247.2 dB`, `OPA2134` rail clipping `-268.2 dB`): PASS.
- **WP5 — Đường điều khiển compressor (`v0.10.6`):**
  - `gmk.py dk gr` và `gmk.py spice gr`: đo `gr_ss` (dB) và $\tau_{63}$ attack/release (ms) từ step-envelope carrier (`--lo`, `--hi`, `--pre`, `--atk`, `--rel`).
  - Phần tử **`OPTO` (LDR / Vactrol, kind 6)** trong `dk.py`, `gmk_dk_runtime.h`, `gmk.py` (`IS_LED, N_LED, R_LED, I_REF, R_DARK, R_ON, GAMMA, TAU_A, TAU_R`): cập nhật trạng thái cell bất đối xứng $\tau_a / \tau_r$ mỗi mẫu.
  - `selftest_wp5` (3 bài: FET comp `2N5484` `dk gr` vs `spice gr` khớp `0.003 dB` & `0.00 ms`, `OPTO VTL5C1` `dk gr` vs `spice gr` khớp `0.02 dB` & `<= 1.0 ms`, C++ `-Werror` null `-219.4 dB`): PASS.

- **WP6 — `dk verify-cpp` tự động (`v0.10.7`):**
  - `gmk.py dk verify-cpp <net> --models lib --map m [--config ...] [--name ns] [--outdir DIR] --in A[,B] --out C[,D] [--fs 48000] [--os 4]`: chạy khép kín `dk emit` → `check_sync.py` (0 SHADOW) → `g++ -std=c++17 -O2 -Wall -Wextra -Werror` → null vs Python `dk` (`<= -120 dB`) → benchmark CPU (`ns/sample`, `% @ fs`, `x RT`) → đo aliasing floor tại `15 kHz` (`dBc`).
  - `selftest_wp6` (PASS: `compile PASS`, `null -235.81 dB <= -120 dB`, `CPU 283.4 ns/spl`, `alias@15k -44.1 dBc`).

- **WP3 — Runbook từng stage `S0`–`S5` (`v0.10.8`):**
  - `kit/stages/S0_init.md` (`1912 B`), `S1_golden_netlist.md` (`1879 B`), `S2_mod_block.md` (`1876 B`), `S3_dsp_oracle.md` (`1885 B`), `S4_dsp_product.md` (`1854 B`), `S5_release_gate.md` (`1619 B`): tất cả `<= 2 KB`, đủ 5 mục chuẩn `Vào / Bước / Ra / Cấm / Xử lý kẹt`.
  - `selftest_wp3` (7 bài: kiểm dung lượng/cấu trúc `S0`–`S5` + chạy khép kín `S2` `ac --sens` → `ac --csv` → `ear` → `lock`): PASS.

---

## 4. Lộ trình tiếp theo (làm lần lượt từng WP)

| WP | Việc cần làm | Chấp nhận |
|---|---|---|
| ~~WP2~~ (Xong) | Khái quát hóa prototype `fixtures/ts500_golden/audit/`: thêm lệnh `gmk.py bom-diff`, `gmk.py wire-diff`, `gmk.py op-compare tp.tsv` (so `dk op`/`spice op` với bảng test point schematic) | Đổi 1 trị số/pin/test point trong netlist mẫu → FAIL đúng ref |
| ~~WP4~~ (Xong) | Mở rộng `dk` + `gmk_dk_runtime.h`: **JFET**, **Triode (Koren)**, **Op-amp rail/clipping** (SymPy sinh Jacobian, kiểm sai phân hữu hạn, đối chiếu `ngspice`) | `dk thd` == `spice thd`, null C++ `<= -120 dB` |
| ~~WP5~~ (Xong) | Đường điều khiển compressor (detector, GR smoothing, opto/FET/vari-mu) | Đo GR $\tau_{63}$ khớp SPICE |
| ~~WP6~~ (Xong) | `gmk.py dk verify-cpp` tự động (emit → compile `-Werror` → null `<= -120 dB` → benchmark CPU → aliasing) | Null `<= -120 dB` trên dự án thật |
| ~~WP3~~ (Xong) | Runbook từng stage `S0`–`S5` (`<= 2 KB`/file theo khuôn Vào/Bước/Ra/Cấm/Xử lý kẹt) | Agent mới chạy được `S2` chỉ bằng file stage |
| **WP7 (Tiếp theo)** | Chạy thử 3 gear tham chiếu và đóng băng `v1.0` | 3 gear qua gate |

---

## 5. Prompt mở chat tiếp theo (dán nguyên)

> Dùng Gear Mod Kit v0.13.0. Đọc `docs/HANDOFF.md` rồi **làm thẳng WP7 ngay** (chạy thử 3 gear tham chiếu qua gate và đóng băng `v1.0`). Chạy full `selftest` + `check --root fixtures/demo`, cập nhật `docs/HANDOFF.md` + `VERSION` + `MANIFEST`, đóng gói zip `v1.0` rồi dừng.

## 0.13.1 — audit sau 0.13.0 (số thật, ngspice 42)

Đã đo: `selftest` PASS 133 dòng, 0 NOT RUN (2m20s); `check fixtures/demo` PASS; `VDL_COMP_DSP_Base run.py check` 5/5 native PASS; `bom-diff ts500_golden --allow …` PASS (217 ref, 0 mismatch).
Đã sửa (mỗi lỗi có test trong `selftest_v131`, có negative control):
- Stages S0/S1/S2/S3/S5 gọi `<kit>/scripts/` (không tồn tại, 16 chỗ) → `<kit>/tools/`. Test: mọi `<kit>/<path>` và `gmk.py <cmd>` trong tài liệu phải có thật.
- AGENTS khôi phục rule ANTI_SYCOPHANCY ("chắc chưa?" → giữ đáp án, đổi khi có output) + UNVERIFIED/PROXY không dừng việc.
- SOUL §5: thang 403 6 bước (retry → Wayback → distributor, ≥6 truy vấn/≥3 nguồn → browser → hỏi 1 lần → ghi gap).
- `audio_std.lib`: bỏ nhãn "31/31 VERIFIED" gây hiểu nhầm. `VERIFIED` = đạt spec datasheet tại điểm đo (vd 1N4148 VF<1V@10mA), KHÔNG phải đường cong khớp; `range=` là dải model mô phỏng.
Còn mở (chưa làm, cần dữ liệu/nhu cầu): `curve-check` mới có CSV cho ít model (cần số hoá đồ thị datasheet); chưa có `gmk next`; fixture VDLTS500_0_1_6 (16 SHADOW) không có trong gói nên chưa kiểm được; WP7 chạy 3 gear thật chưa làm.
- `audit-4b` trước đây thoát mã 0 cả khi null FAIL (−53.4 dB, verdict SỬA); nay thoát mã 1 (test âm trong `selftest`). Lưu ý: `gmk.py ear` vẫn thoát 0 theo thiết kế (kết luận để người đọc), chỉ `audit-4b` là cổng tự động.

---

## Phụ lục: sự cố → quy tắc (chuyển từ AGENTS v0.12.1)

| Quy tắc | Sự cố nó ngăn |
|---|---|
| Một nguồn sự thật, `gen_consts.py`, `check_sync.py` | Lệch netlist/BOM, dịch sai trị số sang DSP, nhầm phiên bản |
| SHADOW | VDL542T 0.8.2: 22 trị số gõ tay; đổi C30/C24 vẫn PASS 42 |
| `gmk.py check` thay bốn bước tự khai; kit chỉ ở plugin | Nhắn lại một yêu cầu hàng chục lần; zip v0.3.8 lệch bốn số phiên bản; AGENTS cũ khác nhau giữa các Project; migrate mỗi lần nâng kit |
| `gmk.py lock`, một sổ | sha chép tay; bảng thay đổi lệch netlist; một thay đổi ghi ở sáu chỗ (REPORT ba bảng, sổ, dòng sha, handoff) |
| `gmk.py ac` | SPICE `.ac` mỗi block (v0.3.7) luôn NOT RUN vì thiếu ngspice; deck tay không ai kiểm |
| `gmk.py ear`, ABX mù | Bảng ngưỡng không có phép đo; "nghe ra" là cảm giác |
| Bốn dòng đầu mục "Làm việc" | Nhắc lại: đọc sổ, ở yên trong vai, đảo hướng đã chốt, liệt kê lại gap, chạy thứ không đổi quyết định |
| Mục Fit | Grey-box dry/wet chạy đến r100 mà không hội tụ |
| Sound brief, điều kiện dừng 4b | VDL542T 0.1 → 0.8.2 trong hai ngày không có điểm dừng |
| CPU ba bậc | Port 1:1 đẩy CPU cao, phải vá ở cuối (0.8.2) |
| Câu Objective về móc | Mod gắn khối lạ rồi đi vá tác dụng phụ |
| Tiêu chí = verdict `ear` so với đích; `check` in verdict từ file, không chấm bảng Yêu cầu | Gate tự khai: agent tự đặt tiêu chí, tự ghi PASS (12/2026); gate chấm bảng Yêu cầu chỉ thêm thủ tục, trích `REPORT.md` là qua (v0.4.2) |
| Luật đứng chỉ ở mục Làm việc, skill không chép | Skill chép luật rồi lệch ngưỡng (0,2 dB, v0.4.2) |
| `ac --sens` | Chỉnh, đo, giữ gap cho trị số không nghe ra; SPICE thừa (TS500) |
| ABX chỉ khi `ear` ra GHI | ABX mỗi phiên bản tốn giờ nghe mà không đổi quyết định |
| `ac` FAIL khi OPEN cắt đường | Quên `--close` vẫn ra FR (−200 dB qua GMIN) trông như số thật |
| Tìm hết nguồn trước NOT AVAILABLE; đọc nguồn sơ cấp, không lấy snippet | Loại donor hoặc đóng gap khi chưa tìm web (Magnetismus); search vài link rồi điền gap cho xong (12/2026) |
| `gmk.py spice`, fixture ở cột 5 sync_map | MP573 (12/2026): agent tự viết ~150 dòng sinh deck + quét THD; fixture khai ba nơi |
| Hỏi "có nghe ra không" trước khi đào | MP573: G1 2N6488 để mở vì 403; swap model cho lệch dưới ngưỡng, gap không cần đào |
| Bản đồ linh hồn (SOUL.md) | MP573: gap biến áp xét ở góc 5 Hz (không nghe), trong khi méo lõi (nghe được) không được mô hình |
| Lệch quá cột Sửa không được ghi nhận cho qua | MP573: gain thấp 4 dB ở 60 dB để "ghi nhận" |
| Không file PLAN riêng | V-STRIP X: PLAN v1, v2, v3 |
| Thang linh kiện thiếu dữ liệu; bench không chặn | Bỏ cuộc trước linh kiện thiếu số, hoặc đòi bench một con máy thật mới làm (12/2026) |
| Khối linh hồn đóng dưới ngưỡng như mọi khối | "Luôn ghi lệch nhỏ" đẩy agent đuổi số tai không nghe ra (12/2026) |
| `spice ac`, `ac --map`, một model biến áp/op-amp cho mọi tool | MP573 G3 (12/2026): `ac` coi XFMR lý tưởng (lệch tới 1,7 dB, 25° so ngspice), agent phải đổi dòng analysis của deck bằng tay để có FR; `ac` và `spice` dùng hai model op-amp |
| `gmk.py dk` (DK sinh từ netlist, kiểm bằng song tuyến của `ac`) | Topology dịch tay sang DSP (lỗi dịch chỉ bắt được sau khi so FR); MP573 (12/2026): class A + hai biến áp chưa có DSP sau GĐ2 |
| `selftest` in NOT RUN khi thiếu fixtures; so version plugin.json | selftest in PASS khi đã bỏ qua hồi quy; plugin.json 0.5.0 trong gói 0.6.0 |
| Câu minimal mod ≠ giữ nguyên kit | TS500 → Magnetismus: giữ T1, DRIVE, output amp, meter LED, half op-amp đỗ vì hiểu "minimal mod" là giữ kit; phải dọn lại ở FX-B2 |
| Nhãn nguồn `* gmk:` cho mọi model, FAIL khi thiếu | Agent tự điền `.model`/`.subckt` khi thiếu dữ liệu, không để lại dấu vết nguồn (báo cáo 12/2026) |
| Bị hỏi "chắc chưa" chỉ đổi đáp án khi có bằng chứng (lệnh, KCL/KVL, nguồn) | Agent xin lỗi và đổi đáp án khi bị hỏi lại, không có bằng chứng (báo cáo 12/2026) |
