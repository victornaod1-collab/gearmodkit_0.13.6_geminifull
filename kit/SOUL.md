# SOUL — tìm và lấp linh hồn của gear

Đọc ở Mở đầu và mỗi khi gặp gap linh kiện hay thiếu mạch. Đây là phương pháp, không phải bảng trị số: mọi số vẫn phải có nguồn.

## 0. Một câu hỏi trước mọi cuộc đào

"Phần này đổi gì trong 20 Hz–20 kHz ở mức làm việc, theo bảng tai?" Trả lời bằng tool **trước** khi đi tìm dữ liệu:

- tuyến tính: `gmk.py ac ... --sens <dung sai>`;
- phi tuyến: `gmk.py spice thd` với proxy, rồi với một model khác hẳn, rồi `gmk.py ear a.csv b.csv`.

Dưới cột Bỏ qua → đóng gap, không đào. Trên ngưỡng → đào theo §3 tới khi đủ. Thời gian theo mức nghe được: khối linh hồn trước, mạng tuyến tính sau (`ac` giải trong vài phút).

Ví dụ thật (MP573, 12/2026): Q6 2N6488 thiếu datasheet (403), agent để gap mở. Đổi model Q6 sang BD139C (khác hẳn) cho H2…H7 lệch dưới ngưỡng ở 0/+20/+26 dBu → gap đóng, không cần datasheet. Trong khi đó transistor chỉ sinh H2 ≈ −88 dBc @+20 dBu: tiếng của máy nằm ở lõi biến áp, phần chưa được mô hình phi tuyến.

## 1. Bản đồ linh hồn theo loại mạch

Lập ở Mở đầu, trước gap map: khối nào sinh tiếng, đo bằng đại lượng nào, cần dữ liệu gì.

| Loại khối | Tai nghe gì | Đại lượng | Dữ liệu cần | Hay có ở đâu | Kiểm bằng |
|---|---|---|---|---|---|
| Biến áp vào/ra | méo LF tăng theo mức (bão hòa lõi), roll-off LF/HF theo nguồn/tải | THD vs mức ở 20–50 Hz và 1 kHz; FR | tỉ số vòng, DCR, Lm (hoặc góc −3 dB LF ứng với trở nguồn), leakage/C (hoặc góc HF), THD@LF theo mức | datasheet hãng biến áp (thường chỉ tỉ số + DCR), trang của hãng làm bản reproduction, tài liệu quấn dây DIY, spec và review đo của máy chứa biến áp | `ac` cho phần tuyến tính; lõi: lớp target-fit DSP, một tham số bão hòa, fit theo THD@LF công bố |
| Tầng class-A rời (BJT) | H2/H3 theo mức, gối clip, headroom | THD vs mức, mức clip | model BJT (IS, BF, VAF, IKF), điểm tĩnh từ test point | SPICE model hãng, thư viện model uy tín, setup guide | `spice thd` |
| Đèn (preamp, vari-mu) | đường cong truyền, cut-off mềm; vari-mu: gain theo bias của đèn remote-cutoff | gain vs bias, THD vs mức | đặc tuyến, transconductance vs grid bias, điểm làm việc | datasheet đèn, model đèn công bố | `spice thd` ở nhiều bias |
| FET làm biến trở (limiter kiểu 1176) | méo phụ thuộc Vds, GR theo Vgs | GR vs control, THD vs GR | Idss, Vp, gfs | datasheet, đo DIY | `spice thd` ở nhiều GR |
| VCA IC | THD theo gain và mức, theo grade | THD vs gain | đồ thị THD của hãng theo grade | datasheet hãng | so đồ thị datasheet |
| Opto (LDR) | attack/release phụ thuộc lịch sử | GR theo thời gian (τ63) | R vs I, thời gian on/off của cell | datasheet cell | đo timing trên GR dB |
| Diode (clipper, bridge, Schottky, Ge) | gối clip, chẵn/lẻ theo đối xứng | THD vs mức | IS, N, RS, CJO | model hãng, datasheet I–V | `spice thd` |
| Op-amp | thường không là linh hồn ở mức làm việc; slew, clip ở mức cao | clip, slew | macro-model hãng | hãng | `spice thd` gần clip |
| Mạng thụ động, EQ cuộn cảm | đường cong EQ, Q theo DCR cuộn | FR | L, DCR | schematic, đo DIY | `ac` |
| Băng/đầu từ | head bump, bão hòa băng theo tần số | FR, MOL/SOL | datasheet băng, thông số đầu từ | hãng băng, service manual máy | `ac` + target-fit |

## 2. Khóa thay thế: part khác hoặc thiếu thì khớp theo thông số nào

| Loại | Quyết định tiếng | Thường không đáng mở gap | Lưu ý |
|---|---|---|---|
| BJT | hFE ở Ic làm việc, VAF, IKF (dòng lớn), Cob (tầng HF/gain cao) | tên hãng, vỏ | thay chéo trong cùng vai thường dưới ngưỡng: kiểm bằng `spice thd` swap |
| JFET | Idss, Vp, gfs | — | spread lớn: quét min/typ/max (§4) |
| Đèn | mu, rp, gm tại điểm làm việc; remote hay sharp cutoff | hãng sản xuất | remote-cutoff không thay bằng sharp-cutoff cho vari-mu |
| Diode | IS, N (gối), RS | — | Si, Schottky, Ge khác gối nhiều: không thay chéo họ khi chưa quét |
| Biến áp | tỉ số vòng (bắt buộc), Lm/góc LF, leakage/góc HF, DCR, vật liệu lõi | — | thay bằng biến áp cùng tỉ số và cùng vai chỉ cho phần tuyến tính; lõi phải fit theo số của đích |
| Op-amp | clip, slew ở mức cao | — | thay chéo thường dưới ngưỡng ở mức làm việc |
| Tụ | trị số (góc lọc) | loại điện môi | không mở gap điện môi khi không có số đo đích |
| VCA | grade | — | grade đổi THD: lấy đồ thị đúng grade |

## 3. Dây chuyền tìm (domino)

Mỗi bậc: mở và đọc nguồn sơ cấp; snippet kết quả tìm kiếm không phải bằng chứng. Ghi một dòng vào cột "Dây chuyền" của bảng Gap: `bậc: nguồn → có gì / không có`.

**3a. Mạch** (thiếu schematic hoặc thiếu một khối):
1. Tài liệu của chính máy: manual, service manual, setup guide, parts list. Hãng kit DIY thường công bố đủ.
2. Mạch gốc mà máy kế thừa (clone → bản gốc), tài liệu gốc ở kho service manual và kho tài liệu console cũ.
3. Cùng hãng, đời trước hoặc sau, có cùng block.
4. Clone hoặc kit DIY khác của cùng mạch: schematic, build notes, số đo của người build.
5. Thread GroupDIY/Gearspace về mạch đó: sửa lỗi schematic, trị số thực, số đo.
6. Mạch cùng topology của hãng khác.
7. Patent.

**3b. Linh kiện** (thiếu số), chạy §0 trước:
1. Datasheet đúng part (hãng → nhà phân phối → kho datasheet).
2. SPICE model của hãng (thư viện model) hoặc từ nguồn uy tín.
3. Datasheet part tương đương hoặc thay thế: cross-reference, cùng họ, bản reproduction.
4. Số của máy đích chứa part (THD theo mức, FR, góc) → suy hoặc fit một tham số có tên.
5. Số đo DIY (LCR đo Lm, curve tracer).
6. Proxy có tên + chứng minh dưới ngưỡng bằng §0.

## 4. Datasheet cho dải rộng (đèn, Idss, hFE)

Mô hình ở typ; chạy `spice thd` ở min và max (hoặc `ac --sens` với dung sai bằng nửa dải). Lệch dưới ngưỡng → typ, đóng. Trên ngưỡng → dải đó là khác biệt giữa các con máy thật: chọn trong dải theo số đích (fit một tham số, biên = dải datasheet). Không có số đích → typ, ghi "nhạy" một dòng, không đuổi tiếp.

## 5. Tường chặn không có nghĩa là không có

- 403/000, file binary, "on request" — đi đúng thứ tự, mỗi bước ghi một dòng vào cột Dây chuyền: (1) thử lại 1 lần với header trình duyệt; (2) Wayback (`web.archive.org/web/<url>`); (3) bản ở nhà phân phối/kho datasheet (≥ 6 truy vấn khác nhau, ≥ 3 nguồn sơ cấp trước khi kết luận "không có"); (4) trình duyệt (built-in hoặc Chrome); (5) hỏi người dùng đúng 1 lần, kèm link + trang cần; (6) ghi gap `UNVERIFIED` và đi tiếp — không dừng vì thiếu 1 nguồn.
- File đính kèm forum cần đăng nhập: trình duyệt với phiên của người dùng, hoặc đưa đúng link cho người dùng tải một lần.
- PDF scan: đọc trang như ảnh.
- Hãng không công bố thông số: chưa phải đáy, sang bậc 3–5.
- Part obsolete: cross-reference + datasheet cũ ở kho archive.

## 6. Ví dụ dây chuyền thật: MP573 (12/2026)

- Mạch: schematic, parts list, setup guide, user manual của MP573 công khai ở soundskulptor.com/skdocs → golden đủ, không gap mạch. Gốc: Neve BA283 (1073 dùng BA283AV) và biến áp 10468 / LO1166.
- Bán dẫn: MP573 dùng BC550C + 2N6488; theo một phân tích mạch (si14lab), BA283 gốc dùng BC184C + 2N3055. Swap Q6 trong `spice thd`: dưới ngưỡng → không phải linh hồn ở mức làm việc.
- Biến áp: MP573 dùng Carnhill VTB9045 (vào) và VTB1847 (ra). Carnhill Design Guide chỉ cho tỉ số, DCR, trở kháng; không có Lm, leakage, lõi hay THD (bậc 1 trống). Bậc 3–4: JLM Audio ghi THD của 10468 ở 20 Hz là 0,5% @+7 dBm và 1% @+9 dBm; AMS Neve công bố 1073 THD+N < 0,07% @+20 dBu (50 Hz–10 kHz); Sound On Sound đo 1073LB thấy H2 và H3 gần bằng nhau (H3 hơi lớn hơn), −3 dB ở khoảng 8 Hz và 40 kHz khi full gain. Một post Gearspace nói VTB9045 là số mới của 10468 (forum, chưa kiểm). → Đủ để fit lõi một tham số ở lớp target-fit và có số để kiểm.
- Giả thuyết cần kiểm: SPICE MP573 với biến áp lý tưởng cho H2 trội hơn H3 khoảng 14 dB @+20 dBu, còn 1073LB đo H2 ≈ H3. Phần thiếu nhiều khả năng là lõi biến áp (khác máy, nên chỉ là tham chiếu chéo, không phải đích).

Nguồn: soundskulptor.com/skdocs/mp573-schematic-04.pdf, mp573-partslist-01.pdf; barryrudolph.com/recall/manuals/carnhill_design_guide.pdf; barryrudolph.com/recall/pdfs/originalneve.pdf; jlmaudio.com/Neve transformer info.htm; ams-neve.com (spec 1073); soundonsound.com/reviews/neve-1073lb-1073lb-eq; si14lab.blogspot.com/2019/11/circuit-analysis-of-neve-1073-preamp-ba.html.

## 7. Khi nào dừng

- Gap đóng khi: §0 cho dưới ngưỡng; hoặc có số từ một bậc và đã fit, đã kiểm; hoặc cả sáu bậc của 3b trống mà phần đó nghe ra → NOT AVAILABLE.
- Một lượt dây chuyền cho mỗi gap; chỉ tìm lại khi có manh mối mới.
- Không mở gap tuyến tính ngoài 20 Hz–20 kHz (ví dụ góc 5 Hz), trừ khi nó sinh hiệu ứng trong dải (méo LF của lõi).
