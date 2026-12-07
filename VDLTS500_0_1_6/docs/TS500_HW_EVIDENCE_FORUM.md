# TS500 — số đo phần cứng thật (Sound Skulptor support forum, board 17) — dùng cho VDLTS500 0.1.3–0.1.6

Nguồn: https://www.soundskulptor.com/forum/index.php?board=17.0 (JPK = Jean-Pierre, designer). Đọc 2026-12-01.
Đây là dữ liệu đo duy nhất hiện có của máy thật. Giá trị VAC đo bằng DMM; JPK nói ±10% giữa các máy (pot ±20%); 10 kHz kém tin (băng thông DMM).

## Bảng test chính thức (topic 83, máy tham chiếu JPK). Hai pot ở 10, đo XLR out pin 2–3, TS500 ON
| Input | Điều kiện | Kết quả VAC |
|---|---|---|
| 1 kHz 0.4 VAC | BIAS right | SAT − 9.2 · ~ 7.4 · + 7.1 |
| 40 Hz 0.25 VAC | SAT −, BIAS centre | 7.5" 9.4 · 15" 8.5 · 30" 7.5 |
| 60 Hz 0.25 VAC | như trên | 7.5 · 9.3 · 8.7 |
| 80 Hz 0.25 VAC | như trên | 5.4 · 7.9 · 9.3 ; BIAS right 6.1 |
| 10 kHz 0.25 VAC | SAT −, BIAS left | 2.5 · 4.1 · 5.1 ; 7.5" BIAS right 5.1 |

## Test point (topic 134)
- JPK, 1 kHz 0.4 VAC, pots 10, 30", SAT −, BIAS right: TP1 1.4 · TP2 6.0 · TP3/4/5 2.7 · TP6 2.5 · TP7 4.9 VAC (out 9.2).
- Christoph máy tốt, 1 kHz 0.4 VAC: TP1 1.15 · TP2 5.1 · TP3 2.3 · TP6 2.1 · TP7 4.2. Cùng máy, 100 Hz (30", SAT −, BIAS right): TP1 0.52 · TP2 2.08 · TP3–6 0.97 · TP7 1.94.
- Máy coil lỗi: TP3/TP2 0.49 (1 kHz), 0.567 (100 Hz). Hai coil thay thế chênh ~1 dB bass → dung sai HD1 lớn ở LF.

## SAT −/~/+ của builder (1 kHz 0.4 VAC, BIAS right)
JPK 9.2/7.4/7.1 · Carlos 10.38/8.33/7.63 (topic 106) · Buffstuff 10.84/8.58/7.86 (112) · Christoph tốt 8.1/6.5/6.3, lỗi 10.9/8.7/8.1 (134).

## Khác
- T2 DCR: TP7–0V 5.2 Ω, out hot–cold 23 Ω (topic 304). Biến áp OEP (topic 154). T2 out/TP7 = 9.2/4.9 = 1.88 với R43 1k.
- Bypass 1 kHz 1 Vrms: H3 ≈ −60 dBc (topic 85, qua T1 + output stage + T2).
- HD1: "actual iron core inductor … inductive reactance and core saturation" (trang sản phẩm, tab Tech); hình assembly guide = lõi EI nhỏ, 4 chân, mặt "P" quay xuống. Coil kêu (magnetostriction) khi sine nóng (topic 7416).
- STS (tiền thân): "first coil emulates a tape record head (same inductance) … iron can be driven into saturation" (JPK, groupdiy thread 38353).
- 2 user báo "hành vi expander" (topic 329), chưa ai giải thích.
- R29 đặt mức head bump: 5k nhiều hơn, 20k ít hơn (topic 395). HF roll-off chỉ ở 7.5" và 15" (topic 350).
- T1 (thêm 0.1.6): OEP Z3002 [I: ảnh board, MU524 parts list, DCR 2.2k do JPK nêu]; DCR divider −3.1 dB trước DRIVE.

## Kết luận đang dùng (VDLTS500 0.1.6; thay mục 0.1.3 cũ, các giá trị 0.5367 / 1.11 đã bị thay)
Model 0.1.2 khớp mọi khối trong 0.5 dB, trừ HD1+U2b lệch +6.6 dB → fit `kHeadC` = 0.5099 (HD1 suy ra: Rdc ≈ 1.1 Ω, 7.4 mH @100 Hz → 3.6 mH @1 kHz). Rayleigh 0.24 bị dữ liệu bác (η ≤ ~0.10) → tắt; thay bằng bão hòa tanh `kCoreSatH` = 2.725 (fit lại chung trên tilt Christoph + SAT Mid/Lo, Hi/Lo; cost phẳng khi Hs > 1.7; bật mặc định, `kHd1CoreFit`). T1 DCR divider thêm ở 0.1.6.
Held-out 0.1.6: Christoph 1 kHz −0.01 dB, bảng LF offset tuyệt đối −0.54 dB, 10 kHz ≤ 0.27 dB. bench_jpk 23/23 gate PASS (chạy lại 2026-12-01).

## Đối chiếu sync_map ↔ bằng chứng (L3, 2026-12-06; trang đã mở lưu ở `sources/ev/`, sổ `sources/search_log.tsv`)
| Dòng sync_map | Bằng chứng mở được | Kết luận |
|---|---|---|
| T2_DCR_P 10.4 / T2_DCR_S 11.5 | topic 304 (S001): JPK "TP7 to 0V 5.2 ohms, output hot to cold 23 ohms" | tổng là số đo JPK; chia P1∥P2 / S1+S2 là suy ra → UNVERIFIED (giữ) |
| T1_DCR_P 2100 / T1_DCR_S 2200, ratio 1:1 | RS Z3002E (S009): DCR 2.1k/2.2k, 1:1; partslist: "T1 Ratio 1:1" (Project) | khớp datasheet phân phối; việc TS500 dùng Z3002E vẫn là suy ra (ảnh board/MU524) → UNVERIFIED (giữ) |
| T1_LM 61.2 H | RS không ghi điện cảm; chưa có datasheet OEP đã mở | UNVERIFIED (giữ), việc tìm datasheet OEP: xem search_plan P-datasheet |
| HD1_L 7.4 mH / HD1_R 1.1 Ω | topic 134 (S002) + topic 83 (S003): chỉ có tỷ số TP, không có đo L/R trực tiếp; trang sản phẩm (S010): "iron core inductor … inductive reactance and core saturation" | là fit từ số đo TP → UNVERIFIED (giữ) |
| V+/V− 15 V | setup guide bước 3 "around +16V / −16V"; topic 304 hasanova "+16/-16 VDC" | lệch 1 V so với 15 → ghi vào T2 (REG_ADJ/mức clip), chưa đổi fixture |
| LED (D1…D17 GRN/YEL/RED) | partslist "High efficiency green/yellow/red"; trang sản phẩm: chỉ nói clip LED; không số hiệu | LED nằm trên board meter (không trên đường tín hiệu), không có dòng sync_map; không cần fixture âm thanh → đóng |
| V/FS ngõ ra | không trang nào (S010, setup guide, manual) có | chỉ còn mức hiệu chỉnh VU ~1 VAC @1 kHz; không có số V/FS → "NOT AVAILABLE" cho kVfs ngõ ra |
Topic mới: 94 (S005) builder lặp lại bảng test topic 83 với DMM 0.384 VAC: SAT L/C/R 9.62/7.73/7.36 VAC (JPK: chấp nhận được, ±10%).
