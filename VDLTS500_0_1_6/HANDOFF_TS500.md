# netlist TS500 golden r2 sha256 1331c01e | VDLTS500 0.1.6 (2026-12-01) | HANDOFF
- Đích đo: số đo phần cứng forum Sound Skulptor (DECISIONS.md, Project claude/TS500_HW_EVIDENCE_FORUM.md); bench tests/bench_jpk.cpp 23/23 gate PASS (đếm lại 2026-12-01; số "18" trước đó là đếm sai).
- HD1: kHeadC 0.5099 [fit JPK TP3/TP2] sửa lỗi +6.6 dB của 0.1.2; held-out LF −0.54 dB, 10 kHz ≤0.27 dB, Christoph 1 kHz −0.01 dB.
- HD1 lõi: tanh kCoreSatH 2.725 [target-fit, UNVERIFIED, kHd1CoreFit tắt được]; dữ liệu chỉ ràng buộc Hs ≥ ~1.4. Rayleigh tắt (sai dấu).
- Class A Q1/U13 dịch từ schematic: TP7 −7.64 V / +13.5 V; output ≤ 0 dB = pot P2 trước tầng này (đổi base DspCore, ghi trong file).
- A/B 0.1.2↔0.1.4 cùng loudness (synthetic drum/bass/vocal/mix, Lo/Mid, 15", EQ~, 3 mức DRIVE): null −24…−39 dB ở xanh, −13…−17 dB ở nóng.
- Gap: T1/T2 lõi (part không công bố), HD1 trên TP2 6 VAC, HD1 mức rất thấp, tải sau T2 (10 kΩ giả định), Z2V4. Trả HW: giá trị HD1 vào netlist; nối thứ cấp T2.
- 0.1.5 4b: bỏ qua nhánh switch có trọng số 0 → CPU 0.0587 → 0.0480 s/s (−18%), null 54/54 tổ hợp trùng bit với 0.1.4; gạt switch lệch ≤ −32 dB, click không đổi. Bước 4b kế tiếp lợi < 5%: dừng.
- 0.1.6: T1 = OEP Z3002 (ảnh board + MU524 parts list + DCR 2.2k JPK). DCR divider −3.1 dB trước DRIVE: model 0.1.5 nóng hơn máy thật 3 dB; nay DRIVE 10 của JPK = network max +0.2 dB. Lõi T1 fit THD datasheet. bench 23/23, CPU 0.0501 s/s.
- HD1 lõi: CHỐT bật (2026-12-01). NOT RUN: VST3/pluginval/DAW, nghe thử. Gap: T2 part.
