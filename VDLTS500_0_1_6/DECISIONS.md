# TS500 (donor = đích) | Quyết định — VDLTS500

## Gate

- board: MAIN
- map: sync_map.tsv
- lib: spice/models.lib
- sources: sources/manifest.tsv
- dsp: source/ModelData.h+sync_map.tsv@MAIN

## Netlist (nguồn duy nhất)

| Tên | File | sha256 (8) | Ngày | Từ |
|---|---|---|---|---|
| TS500 golden r2 | `netlist/TS500_r2_golden.net` | 1331c01e | 2026-12-01 | golden (Project, sha text Project; DSP khớp: VDLTS500 0.1.4 `ModelData.h`: PASS 36 hằng, `--board MAIN`; bản chép nguyên = `netlist/TS500_r2_golden.net`) |
| TS500 r3 HD1 Foster | `netlist/TS500.net` | 278d31f2 | 2026-12-06 | TS500 golden r2 |

Bản mới nhất ở dòng cuối. Agent đọc dòng này đầu mỗi phiên.

## Đích và cách đo (chốt 2026-12-01)

- Tham chiếu: số đo phần cứng thật trên forum Sound Skulptor (JPK + 4 builder), Project `claude/TS500_HW_EVIDENCE_FORUM.md`. Bảng test chính thức topic 83 ưu tiên; 10 kHz kém tin (DMM).
- Sound brief: (1) xanh: tròn, ấm, gần trong suốt, LF bump theo tốc độ; (2) vàng: nén mềm, đỉnh HF tròn trước (pre-emphasis vào bão hòa), bass dày; (3) đỏ: méo lẻ của clamp/U3b, Mid lệch nửa sóng; (4) OUTPUT cao + DRIVE cao: class A cắt nửa âm (H2); (5) Lo/Mid/Hi khác nhau bằng headroom, không bằng EQ.
- Điều kiện: XLR in, hai pot ở 10 trừ khi ghi khác; DRIVE tái lập bằng TP1 đo được (JPK 1.4 VAC @ 0.4 VAC in).
- Dung sai: tỷ số TP ±0.5 dB; bảng LF ±1 dB sau offset chung, offset tuyệt đối ±1 dB; 10 kHz ±1 dB.
- Ngưỡng: tai người (bảng AGENTS.md).
- Mốc mức của donor: setup guide TP2 6.5 VAC = 3 dB dưới clip (13 V pk); 0 dBFS = +22 dBu.

## Gap

| Gap | Ảnh hưởng | Cần gì để đóng | Proxy đang dùng |
|---|---|---|---|
| HD1 bão hòa lõi trên TP2 6 VAC | HD1, mức đỏ | Sweep TP3/TP2 theo mức ở 100 Hz trên một máy | tanh `kCoreSatH` 2.725 [target-fit, UNVERIFIED, tắt được] |
| HD1 Rayleigh/hysteresis mức rất thấp ("expander", topic 329) | HD1, đuôi reverb | TP3/TP2 ở TP2 0.1–1 VAC | tắt (η = 0; dữ liệu cho η ≤ ~0.10) |
| HD1 giá trị chưa có trong netlist | HD1 | HW ghi Rdc/L vào netlist | `kHeadC` 0.5099 trong DSP |
| T1: OEP Z3002 [I: ảnh board, MU524 parts list, DCR 2.2k] — ĐÓNG 0.1.6 | I/O | — | Z3002E datasheet: DCR 2k1/2k2, 61.2 H, THD 1% @ +20 dBu (giả định 20 Hz) |
| T2 part (không khớp A262A2E, VTB1847, CMOQ-2S) | class A LF | Số part | DCR 5.2/23 Ω cho tải class A; lõi lý tưởng (kéo từ ~0 Ω) |
| Tải sau T2 | class A ngưỡng âm | Thiết bị của người dùng | 10 kΩ |
| Z2V4 đường cong | SAT Mid/Hi | Datasheet/đo | đường cong điển hình; kiểm gián tiếp qua tỷ số SAT (PASS) |

## Block

### HD1 + U2b — PASS (netlist TS500 golden r2)

- Thay đổi: "U2b nghịch đảo đúng coil, tỷ số 1" → tỷ số c: ρ(s) = c·Zf∞·Y(s). `kHeadC` 0.5099 (fit trên JPK TP3/TP2 1 kHz). Suy ra HD1: Rdc ≈ 1.1 Ω, 7.4 mH @100 Hz → 3.6 mH @1 kHz.
- Lõi: tanh `kCoreSatH` 2.725, fit bình phương nhỏ nhất trên tilt Christoph + SAT Mid/Lo, Hi/Lo (5 máy). Hàm cost phẳng khi Hs > 1.7: dữ liệu chỉ nói HD1 gần tuyến tính ở TP2 2–6 VAC.
- Kết quả: `tests/bench_jpk.cpp` 23/23 gate PASS (đếm lại 2026-12-01; số "18" trước đó là đếm sai). Held-out: Christoph 1 kHz −0.01 dB; bảng LF offset tuyệt đối −0.54 dB (0.1.2: +6.06); 10 kHz ≤ 0.27 dB (0.1.2: +5.8).
- Phương án đã bỏ: Rayleigh 0.24 (0.1.2: sai dấu với dữ liệu, held-out FAIL 1.0 dB); tanh 1.11 (0.1.3: fit trên một điểm, cost 0.21 vs 0.126, SAT trôi 0.38 dB).

### Class A output — PASS (dịch schematic, không fit)

- Q1/U13: sink 1.25/39 = 32 mA → nửa âm TP7 cắt ở −Iq·(5.2 + (23 + R43∥10k)/4) = −7.64 V; nửa dương +13.5 V [I]. P2 (OUTPUT) trước tầng này: `output` ≤ 0 dB = P2, > 0 dB = gain số sau model.
- Kết quả: DRIVE max, OUTPUT 0 dB: H2 xuất hiện từ −30 dBFS (−48.6 dB); OUTPUT −12 dB: H2 −84 dB. JPK 1 kHz row (TP7 6.9 V pk, tải DMM) không chạm ngưỡng 8.4 V.

### T1 input transformer — PASS (0.1.6)

- DCR divider 2k1+2k2 vào R1+R2: −3.1 dB trước DRIVE. Model ≤0.1.5 nóng hơn máy thật 3 dB. Bằng chứng: DRIVE cần cho TP1 JPK = 5.06× vs network max 4.94× (trước: 3.54×, lệch −2.9 dB không giải thích).
- Lõi: i = φ/L + aφ³, a = 0.752 fit THD 1% @ +20 dBu 20 Hz, nguồn/tải 10k. TS500 (nguồn 50 Ω): 40 Hz +12 dBu 0.03%, 20 Hz +20 dBu 1.4%.

### Sản phẩm vs Oracle 0.1.6 (S5, L34/L35, 2026-12-07) — SỬA, chưa đạt

- audit-4b `--dsp .` mode=1 ở −20/−10/0 dBu: `tests/audit4b_TS500_mode1.txt` null −9,7 dB. Nguyên nhân đo được (`tests/L34_PHASE_ANALYSIS.txt`, `tests/L34_LINEAR_SPLIT.txt`, tái chạy `python3 -I tests/l34_linear_split.py`): lệch pha 18,2° ở 1 kHz do HD1 của Oracle (RL cố định) khác sản phẩm/JPK (TP3/TP2 phẳng −6,94 dB); cấu hình DG412 của Oracle phải là `U6=1001,U7=1100,U8=1100` cho speed=1 eq=1.
- HD1 Foster KHÓA (netlist TS500 r3, sha 278d31f2; L37, `tests/L37_FOSTER_FIT.txt`) + V/FS ngõ ra = 51,9 (L40; = 34,30 dB, suy từ Oracle, quyết định của agent, không phải của user; V/FS vào 13,790838 V trong `source/ModelData.h`): `tests/audit4b_TS500_mode1_r4_vfs51.txt` gain B/A −0,007 / +0,001 / −0,002 dB ở −20/−10/0 dBu (BỎ QUA < 0,1 dB); pha +0,90° (BỎ QUA < 5°). −20 dBu: PASS (null −36,1 dB được miễn vì chỉ lệch pha 0,9°, dư sau bù −65,3 dB). −10 dBu: H2 −56,9 (Oracle) / −95,1 (sản phẩm) dBc, trên ngưỡng −60 ⇒ SỬA; 0 dBu: H2 −53,7/−65,4 và H3 −81,6/−65,5 ⇒ SỬA. Việc kế: L43 (H2/H3 sản phẩm vs Oracle).
- `dk verify-cpp --oracle-spice` (kit sau L36): `tests/verify_cpp_TS500.txt` null −198,28 dB (PASS ≤ −120), dc 9,2e-11 V, alias@15k −68,6 dBc; oracle ngspice lệch gain 0,0826 dB và hài 0,21 dB (cổng kit 0,05/0,2 dB FAIL; dưới ngưỡng tai 0,1 dB gain; nguyên nhân L44). `dcok=0` cũ đã sửa (L36).
- CPU: `tests/cpu_TS500_0_1_6.txt` 0,0715 s/s (product_test 19 PASS / 0 FAIL).
- check_sync (Gate `dsp:`): 58 hằng, 0 shadow, 0 mismatch (`tests/header_refactor_check.txt`).

### TS500 r3 HD1 Foster · HD1 HEAD_COIL — GAP (netlist TS500 r3 HD1 Foster 278d31f2, từ TS500 golden r2)

| Ref | Cũ → mới | Pin | Lý do / nguồn |
|---|---|---|---|
| MAIN.HD1 | UNMARKED → — | removed | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS1 | — → 0.0018038 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS2 | — → 0.00093454 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS3 | — → 0.0010462 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.LHS4 | — → 0.0035797 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHD0 | — → 1.043 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS1 | — → 13.355 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS2 | — → 23.684 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS3 | — → 83.026 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |
| MAIN.RHS4 | — → 7.9019 | added | L37 HD1 HEAD_COIL R+L cố định -> mạng Foster R-L (JPK TP3/TP2 phẳng); tests/L37_FOSTER_FIT.txt, tests/L34_PHASE_ANALYSIS.txt; UNVERIFIED (số cuộn không đo) |

- Kết quả: audit-4b so với Đích (Oracle), SAU L43 (dk.py/runtime/deck: dòng breakdown zener chỉ chiều ngược; models.lib giữ nguyên): `tests/audit4b_TS500_mode1_r5_dkfix.txt` gain −0,03 dB, pha 0,9° BỎ QUA, −20 và −10 dBu BỎ QUA (Oracle H2 −144,7 / −132,9 dBc), 0 dBu SỬA còn đúng một hàng: H4 Oracle −71,9 / sản phẩm −83,3 dBc (sàn tham chiếu −72,0; Oracle chỉ cao hơn sàn 0,1 dB, sản phẩm thấp hơn Oracle 11,4 dB) — CHƯA chứng minh dưới ngưỡng tai, chờ ABX của Thang; bản trước L43: bản r4 (trước L43, SỬA, đã thay bằng r5) (−10 và 0 dBu SỬA do H2/H3); `tests/verify_cpp_TS500.txt` null −198,28 dB; CPU `tests/cpu_TS500_0_1_6.txt` 0,0715 s/s (đo trên golden r2; header net-tracked r3 đồng nhất). Cuộn không đo ⇒ UNVERIFIED.
- audit-diff (S3, dk vs ngspice, 07/12 sau L43): `tests/audit_diff_TS500.txt` 1A không FAIL (2 nút bộ chỉnh lưu VU = INDETERMINATE, ca L29), 1B bỏ qua (phần tử phi tuyến trên đường tín hiệu), 1C gain lệch 0,000 dB, hài lệch tối đa 0,13 dB (hàng solver, ngưỡng 0,2) và 0,56 dB (hàng model, ngưỡng 1,0).
- ACCEPT tests/audit4b_TS500_mode1_r5_dkfix.txt: H4 ở 0 dBu, Oracle −71,9 dBc so với sàn −72,0 (lệch 0,1 dB, sản phẩm −83,3 thấp hơn); Thang quyết bỏ qua ngày 07/12, không ABX.
- ACCEPT tests/verify_cpp_TS500.txt: oracle ngspice lệch gain 0,0823 dB (< 0,1 dB BỎ QUA theo bảng tai) và hài 0,56 dB (< 1 dB BỎ QUA); cổng kit 0,05/0,2 dB chặt hơn bảng tai, chưa chỉnh (L44); null −198 dB, dc 7,7e-11 V PASS. Chạy lại 07/12 sau L43.
- Phương án đã bỏ (L43): đổi card Z2V4 (BV 2,6512 NBV 8,3976) + hằng kD914/kZf trong source cho khớp nhau (`docs/L43/L43_models_lib.patch`): audit-4b 0 dBu chạy lại 07/12 = SỬA H3 (Oracle −75,2 / sản phẩm −66,9 dBc) và chẵn/lẻ đổi chiều, tệ hơn vá dk.py một mình; còn đổi baseline Oracle bằng số khớp với hằng sản phẩm (vòng tròn). Không áp.
- Phương án đã bỏ: giữ HD1 R+L cố định (lệch pha 18,2° @1 kHz, null −9,7 dB, L34); tự thêm H2 cho sản phẩm trước khi biết nguồn H2 của Oracle (L43, tránh "bù" số không nghe ra).

## Thứ tự block còn lại

1. ~~Nghe thử A/B → chốt lớp target-fit HD1~~ **CHỐT 2026-12-01: `kHd1CoreFit=true` (bật).** Lý do: goal = giống máy thật; lớp fit theo số đo máy thật, tắt thì SAT Mid/Lo, Hi/Lo lệch khỏi dữ liệu. Không cần tai để quyết. Việc còn lại của người dùng: nghe kiểm, báo nếu nghe ra lỗi (chỉ khi đó mới đổi).
2. 4b CPU: tanh, HeadError (8 nhánh R-L/R-C), class A.
3. T1/T2 — bị chặn bởi gap part.

## CPU (mỗi phiên bản DSP, cùng máy)

| DSP | Netlist | CPU | Cách đo | Null với oracle |
|---|---|---|---|---|
| 0.1.2 | golden r2 | 0.0501 s/s | wall time stereo 48 kHz, g++ -O2, container cũ | — |
| 0.1.3 | golden r2 | 0.0591 s/s | như trên | — |
| 0.1.4 | golden r2 | 0.0587 s/s | min 3 lần, /tmp/cpu.cpp Mid EQ- | oracle |
| 0.1.5 | golden r2 | 0.0480 s/s | như trên | trùng bit 54/54 tổ hợp; switch ≤ −32 dB |
| 0.1.6 | golden r2 | 0.0486 s/s | `tests/PRODUCT_TEST.txt`, container cũ | âm thanh đổi có chủ đích (T1) |
| 0.1.6 | golden r2 | 0.0715 s/s | `tests/cpu_TS500_0_1_6.txt`, min 3, sandbox 2,1 GHz (chậm hơn container cũ; header net-tracked 0.0715 vs cũ 0.0736) | audit-4b SỬA: null −9,7 dB (Oracle HD1 RL cố định, xem 'Trả lại từ DSP' 2026-12-07); −36,1 dB với HD1 Foster (chẩn đoán) |
| 0.1.6 (D3 48k) | TS500 r3 | 1296,9 ns/stereo_spl · 6,23% (0,0623 s/s) | `tests/cpu_TS500_0_1_6.txt` (stereo 5 s, min 3, g++ -O2); Newton: 0 (closed-form); Oracle DK: 36221,6 ns/spl, newton=7,75/100 | audit-4b r5 (`tests/audit4b_TS500_mode1_r5_dkfix.txt`): −20/−10 BỎ QUA, 0 dBu H4 `ACCEPT` |
| 0.1.6 (D3 96k) | TS500 r3 | 1296,0 ns/stereo_spl · 12,44% (0,1244 s/s) | cùng máy, g++ -O2, min 3; Newton: 0 (closed-form) | — |
| 0.1.6 (D3 192k) | TS500 r3 | 1295,0 ns/stereo_spl · 24,86% (0,2486 s/s) | cùng máy, g++ -O2, min 3; Newton: 0 (closed-form) | — |

## Trả lại từ DSP

- 2026-12-01 · HD1 (gốc) · Netlist ghi `HD1 HEAD_COIL UNMARKED`; số đo forum cho Rdc ≈ 1.1 Ω, L ≈ 7.4 mH @100 Hz / 3.6 mH @1 kHz (lõi sắt tổn hao dòng xoáy, mạng nghịch đảo U2b với c = 0.51). Đề nghị HW ghi giá trị này vào netlist.
- 2026-12-07 · HD1 (L34) · Oracle dùng `HD1 HEAD_COIL` R 1,1 Ω + L 7,4 mH cố định: TP3/TP2 = −1,43 dB, +22,5° ở 1 kHz, JPK đo −6,94 dB phẳng (`tests/BENCH_JPK.txt`; sản phẩm khớp). Mạng Foster suy từ U2b (R0 1,043 Ω; R‖L: 13,355 Ω/1,8038 mH, 23,684 Ω/0,93454 mH, 83,026 Ω/1,0462 mH, 7,9019 Ω/3,5797 mH) khớp đúng ρ(s), Leff 7,08 mH @100 Hz và 3,36 mH @1 kHz (khớp 7,4/3,6 từ JPK) và đưa null audit-4b −9,7 → −36,1 dB (`tests/L34_PHASE_ANALYSIS.txt`, `tests/diag/TS500_hdfoster.net` chưa khóa). Đề nghị HW thay `HD1 HEAD_COIL` trong netlist bằng mạng này và khóa bản mới.
- 2026-12-01 · T2 · Netlist nối S1/S2 nối tiếp; DCR đo out 23 Ω + tỷ số 1.88 gợi ý thứ cấp song song hoặc part khác. Cần HW kiểm lại.

## Verify lại 2026-12-01 (0.1.6, chạy từ đầu)

- bench_jpk 23/23 gate PASS, 0 fail, số liệu trùng file lưu. product_test 19 PASS / 0 FAIL, CPU 0.0509 s/s (lần chạy 2026-12-01, không lưu file; số lưu: `tests/PRODUCT_TEST.txt` 0.0486 s/s). check.py 14 PASS (RT audit, bypass PDC 76). check_sync PASS 36 hằng.
- Giới hạn: `netlist/TS500.net` trong source là bản chép từ text Project trả về; sha 1331c01e là sha của bản chép đó, chưa so byte với blob gốc.
- Build VST3 Linux + pluginval strictness 10: SUCCESS rc 0 (`tests/PLUGINVAL_CLOUD_LINUX.txt`, `evidence/pluginval_2026-12-06_rerun.txt`). Windows/MSVC và DAW: phiên cloud không có công cụ (`evidence/probe_2026-12-06.txt`), build Windows do phiên local (L20); nghe thử = U1 của user.

## Ghi chú 2026-12-01

- Thử Rayleigh η 0.05 (0.1.7): bench 0 fail nhưng CPU +9%; user không yêu cầu → đã revert, bản hiện hành = 0.1.6 (η = 0).
- 2026-12-07 · Phiên bản: `VERSION` = 1.0.0 trùng số của base `VDL_SAT_DSP_Base_1_0_0` (thư mục gốc kit); phiên bản DSP TS500 = 0.1.6 (HANDOFF_TS500.md, START_HERE.md, bảng CPU). Hai số thuộc hai hệ khác nhau, không phải lệch.
## Bảng D2 — Models trong `TS500.net` (đường tín hiệu & ngoài đường âm, 2026-12-07)

| Model | Ref / Board | Trạng thái | Kiểm chứng (`curve-check` / `spice thd` + `ear` ở −10, 0 dBu) | Kết luận |
|---|---|---|---|---|
| `OPA2134` | U1–U5, U9–U12 (MAIN); U14 (METER) | VERIFIED (`ds_ti_sbos058b`) | `SR=19.9 V/us`, `THD=4.7e-5%` | Đạt (VERIFIED) |
| `1N914` | D3 (MAIN, kẹp bão hòa); D8–D9 (bias); D4–D5 (METER) | UNVERIFIED (`ds_vishay_1n4148`) | `curve-check` (`1N4148_if_vf.csv`): 0,82%–8,38% (≤ 10% PASS, median 2,08%) ở 0,1–20 mA; chỉ >10% ở 50–500 mA ngoài vùng làm việc; `ear` khi đổi `RS` 1,155→2,0 Ω: `=> BỎ QUA` (0 dBu H2/H3 lệch 0,0 dB) | Đạt (`ear` dưới ngưỡng) |
| `Z2V4` | D1, D2 (MAIN, kẹp bão hòa) | UNVERIFIED (`ds_onsemi_1n5221b`) | Không có đồ thị I-V datasheet (fit giới hạn `BV=2,2 V, IBV=20 mA, NBV=8,6`); `ear` khi đổi `BV` ±5% (2,09 / 2,31 V): −10 dBu `BỎ QUA`, 0 dBu `=> GHI` (H2..H4 lệch 1,6–2,2 dB); sản phẩm `Ts500Circuit.h` đã khớp `audit-4b` r5 (`ACCEPT` bởi Thang) | Giữ nguyên card (`ACCEPT` r5) |
| `2N6488` | Q1 (MAIN, emitter follower trong vòng hồi tiếp U12) | UNVERIFIED (`onsemi_2n6488_2n6487d`) | `ear` quét toàn dải `hFE` datasheet (`BF=20` và `BF=150` vs `60`): `=> BỎ QUA` (0 dBu gain/H2/H3/H4 lệch 0,0 dB) | Đạt (`ear` dưới ngưỡng) |
| `1N4004` | D6, D7 (MAIN, kẹp nguồn `0V→V+`, `V-→0V`) | UNVERIFIED (`ds_onsemi_1n4001`) | Ngoài đường tín hiệu (phân cực ngược ±15 V); `ear` khi đổi `IS` `5,2e-9→1e-6`: `=> BỎ QUA` (lệch 0,000 dB) | Ngoài đường âm |
| `GRN`, `RED`, `YEL` | LED1–LED10 (METER) | PROXY (`ts500_bom_led`) | Ngoài đường tín hiệu (board `METER`), `check --release` cho phép | Ngoài đường âm |
