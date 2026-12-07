# TS500 netlist golden r2

Bản chép topology từ 4 trang schematic Sound Skulptor, gồm Main, Meter và kết nối giữa hai bo. Main dùng schematic rev 1.4 ngày 12/06/2020. Meter dùng schematic rev 1.1 ngày 21/09/2016. Đối chiếu lắp ráp dùng layout PCB rev 1.5 và Parts List ngày 22/08/2025. Parts List tự ghi schematic rev 1.5. Bộ nguồn cung cấp bản vẽ Main rev 1.4 và bản vẽ Meter rev 1.1.

## Sửa đối chiếu schematic p.2

| Nhóm | Giữ đầu vào | Các chân cùng net ở đầu còn lại |
|---|---|---|
| A | `HB_A_IN` đi tới C23.1, U7.2/.15, RN1.TOP1 và R26.2 | `HB_A_BOTTOM` nối C23.2, C24.2, C25.2, **C26.1, C27.1, C28.1, R28.1** |
| B | `HB_B_IN` đi tới C29.1, U8.2/.15, RN2.TOP3 và R29.2 | `HB_B_BOTTOM` nối C29.2, C30.2, C31.2, **C32.1, C33.1, C34.1, R31.1** |

r1 đặt nhầm tám chân in đậm lên các net đầu vào. C23/C29 là phần tử ngăn hai nhóm dây. Các kết quả phụ thuộc mạng head bump và đáp tuyến từ r1 cần được kiểm lại nếu dùng. r2 lấy giá trị linh kiện theo donor, gồm R3/R4 2,2 kΩ, R60 10 kΩ, R13 10 kΩ, R35 5,6 kΩ và R14–R18 620 Ω.

## File sử dụng

| File | Nội dung |
|---|---|
| `netlist/TS500.net` | Netlist pin-to-net. Mỗi dòng có refdes, loại linh kiện, giá trị và các cặp `PIN=NET`. |
| `netlist/PINS.csv` | Cùng netlist, mỗi chân một dòng với board, trang schematic và trạng thái. |
| `netlist/MODES.tsv` | Ba vị trí của từng công tắc DPDT. Hai pole đổi vị trí cùng nhau. HI/LO chỉ throw trên/dưới theo hình. |
| `BOM.csv` | Parts List đầy đủ theo nhóm, gồm linh kiện lắp, phần cơ khí/socket/PCB và các mục NC. Giữ cột giá trị, refdes và marking theo bản in. |
| `sources/` | Sáu PDF nguyên bản từ gói đầu vào. |
| `audit/` | Bảng nhóm chân chép lại từ bản vẽ và hai script kiểm trên netlist đã xuất. |

`MAIN` và `METER` có namespace refdes riêng. Tên net dùng chung để thể hiện kết nối điện. `-` là throw bỏ hở trên hình. `?` là chân có trên package nhưng tài liệu không chỉ ra kết nối. Cặp `HI/LO` của tụ bipolar chỉ chiều đọc hình. `+` và `-` là cực thật của tụ polarized. `J500` là ID đặt cho các tiếp điểm edge connector đã đánh số trên hình.

## Đối chiếu Setup Guide và User Manual

| Điểm kiểm | Kết quả theo tài liệu gốc |
|---|---|
| Nguồn | Setup §3 đo V+ và V- so với 0V, khoảng +16 V/−16 V. J500 pin 12/14 cấp qua R50/R51 1 Ω. AN-GND pin 5 và PW-GND pin 13 chung 0V. Chassis pin 1 có net riêng, nối nhánh RF đầu vào qua C65. |
| Bypass | Setup §4 và User Manual p.2 khớp SW2. ON nối DRIVE tới pre-emphasis và OUTPUT wiper tới output amp. MID mở cả hai pole, R38 giữ ngõ vào output amp ở 0V. OFF lấy tín hiệu tại BYPASS, sau T1/R1, và vẫn qua output amp/T2. |
| DRIVE / OUTPUT | MAIN.P1 là 10 kΩ linear ở tầng DRIVE. MAIN.P2 là 10 kΩ log ở sau de-emphasis. Xác nhận theo Assembly Guide p.4, Layout p.1 và User Manual p.2. |
| Hiệu chỉnh meter | Setup §5 dùng sine 1 kHz, đầu vào khoảng 1 VAC. Chỉnh MAIN.P1 tới 6.5 VAC giữa TP2 và 0V, rồi chỉnh METER.P1 đến lúc LED đỏ cuối D16 vừa sáng. 6.5 VAC được guide ghi là thấp hơn clipping 3 dB. TP2 nằm tại U4a pin 1/R16, còn nhánh dò Vu2 lấy từ U3b pin 7. |
| Nối hai bo | Schematic p.3 gọi đầu nối Main là JMP1, layout gọi CN1. Bốn contact theo thứ tự vẽ trên p.3 là meter signal, V+, 0V, V-. Meter p.4 vẽ từ trên xuống theo thứ tự đảo chiều, -15V, GND, +15V, GR. Netlist nối theo chức năng contact. |

## Sai khác tài liệu đã xử lý

| Mục | Cách ghi trong gói |
|---|---|
| Meter P1 | Giữ 20 kΩ trong netlist theo schematic p.4 và Layout p.2. Giữ 22 kΩ trong BOM theo Parts List p.3. Setup Guide chỉ định thao tác hiệu chỉnh, không nêu trị số trimmer. |
| Meter D1–D16 | D1–D8 xanh, D9–D12 vàng, D13–D16 đỏ theo schematic và ảnh lắp ráp p.6. Layout p.2 tô 10 xanh/4 vàng/2 đỏ. Parts List in `D13, D16` nhưng Qty là 4, nên cột `refs` mở đủ D13 tới D16 và cột `refs_as_printed` giữ nguyên. |
| Meter R20, C4, D17, D18 | Parts List ghi NC. BOM giữ 4 ref, Qty 0. |
| Decoupling Main | Schematic p.1 ghi `4 x 100n` ở mỗi rail nhưng vẽ đủ 5 ref/rail từ C9 đến C18. P.3 ghi `3 x 100n` ở V- nhưng vẽ C58/C59, đúng với Parts List và layout. Giữ tất cả ref đã vẽ. Tổng nhóm 100 nF ceramic là 28. C31 100 nF film là nhóm riêng. |
| Test pin Main | Parts List gộp TP1…TP10. Layout và Assembly Guide p.3 ghi TP1–TP7, V+, 0V, V-. Giữ 10 header và dùng tên theo layout. |
| Tên IC và marking | MAIN.U1–U5, U9–U12, U14 là OPA2134 theo cột Value của Parts List và theo layout. BOM giữ nguyên marking `OPA134` như bản in. METER.U1–U4 mang giá trị schematic LM339 và order code LM339N theo Parts List. |
| Quy cách linh kiện | R43 1 kΩ/1 W. C3/C7/C41 Main là bipolar 10 µF/16 V và C8 Main là bipolar 100 µF/16 V theo schematic. C60/C61 330 µF/25 V và C1/C2 Meter 33 µF/35 V có đúng cực. D3/D4/D5/D8/D9 giữ 1N914 theo bản vẽ, cột marking của BOM có phương án 4148. |

## Giới hạn nguồn

- **DG412 U6/U7/U8** có đủ 12 chân signal/control đã vẽ trên mỗi IC. Tài liệu TS500 không chỉ net cho bốn chân nguồn/logic 4, 5, 12, 13. Giữ 12 vị trí đó ở trạng thái `unshown`. [Vishay DG412 datasheet, p.1](https://www.vishay.com/docs/61564/dg411.pdf)
- **RN1/RN2** mỗi package chứa 9 × 10 MΩ theo Parts List. Schematic p.2 vẽ 5 nhánh RN1 và 7 nhánh RN2 chung 0V. `TOPn` là thứ tự hàng từ trên xuống trên schematic. PDF không ghi số pad cho các nhánh hoặc kết nối của những nhánh còn lại.
- **T1/T2/HD1** giữ terminal theo hình. T1 1:1, T2 1:2 theo Parts List. T2 có hai sơ cấp song song và hai thứ cấp nối tiếp, với node `T2_SERIES` là điểm nối giữa hai cuộn. PDF không cung cấp pinout vật lý, thông số cuộn dây hay trị số HD1. Contacts CN1 dùng tên chức năng vì sơ đồ không đánh số chân vật lý.
- **Phạm vi** là baseline theo tài liệu gốc. Việc xác nhận đúng mọi pad PCB rev 1.5 cần schematic tương ứng, PCB CAD hoặc đo continuity trên bo.

## Kết quả kiểm tĩnh

| Kiểm | Kết quả |
|---|---|
| Refdes và số lượng BOM có kết nối | **PASS** — 171 Main + 46 Meter. Khớp hai chiều với netlist sau khi gộp 8 pole thành 4 công tắc. J500 là giao tiếp edge của Main PCB. |
| Netlist | **PASS** — 134 net có tên, 610 chân có kết nối, 7 throw hở được vẽ, 12 chân DG412 không có net trong tài liệu. Không thấy ref hoặc chân khai hai lần, hay net có tên chỉ có một đầu nối. |
| Đối chiếu kết nối theo bản vẽ | **PASS** — 134 nhóm dây và trạng thái của 629 chân, theo bảng chép lại từng trang. |
| Vector PDF trang 2 | **PASS** — kiểm đoạn dây dọc qua các junction ở dưới C23/C29 và khoảng hở giữa hai bản cực. |
| Kiểm bắt lỗi | **PASS** — bộ kiểm từ chối r1 và từ chối cả 8 phép tái tạo từng lỗi riêng trên r2. |
| BOM và nguồn | **PASS** — dựng lại BOM từ text trích mới của Parts List và so byte. Sáu PDF đóng gói trùng đầu vào. |
| Các control và meter | **PASS** — 12 vị trí cơ khí của 4 switch và 16 tuyến comparator/LED. |
| PCB pad map rev 1.5 | **NOT AVAILABLE** — đối chiếu được refdes, giá trị và bố trí theo layout. Chưa có dữ liệu đồng PCB để kiểm mọi pad. |
| SPICE / bench | **NOT RUN**. |

## Tự kiểm sau giải nén

Trong thư mục gốc của ZIP, chạy `python audit/verify_connectivity.py` và `python audit/verify_bom_and_modes.py`. Có PyMuPDF thì thêm `--vector` để kiểm hình học trang 2. Truyền `--source-zip /path/TS500_tape_sche.zip` để kiểm byte của PDF nguồn. Có thể truyền netlist r1 đã giải nén qua `--netlist` để tái tạo lỗi đối chiếu.

Các kiểm trên áp dụng cho sơ đồ PDF được cung cấp. Chân nguồn DG412 không vẽ, chân package chưa đánh số, và các khác biệt rev vẫn theo mục giới hạn nguồn.
