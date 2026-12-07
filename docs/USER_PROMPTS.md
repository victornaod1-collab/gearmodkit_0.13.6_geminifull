# Yêu cầu của user (Thang) — gom từ chat 2026-12-06

KHÔNG thuộc kit, KHÔNG vào bản phát hành (cùng CLAUDE.md, AUDIT_BRIEF.md, AGENT_ERRORS.md).
Nguồn: (a) tin nhắn sau compact, trích gần nguyên văn kèm giờ NZ; (b) phần trước compact chỉ có từ bản tóm tắt phiên, KHÔNG đọc lại nguyên văn được → đánh dấu [tóm tắt]. Cột STATE = đã vào `STATE.md` chưa (đã grep 2026-12-06 20:10).

## A. Mục tiêu và định nghĩa xong
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Kit hoàn chỉnh rồi mới phát hành cho nhóm white-box; nghiệm thu TS500 S0→S5 (phương án B) | [tóm tắt] | Mục tiêu |
| 'Xong' = §1b hết [x] có lệnh+số, mỗi sửa FAIL cũ/PASS mới, phiên độc lập xác nhận, user build VST3/pluginval; nửa vời không gửi nhân viên | [tóm tắt] 19:50 'xong là xong như nào' | Ủy quyền + YÊU CẦU BỔ SUNG |
| Kit dùng được cho nhiều người; gear SAU thường là donor DIY trên forum/group; bench có thể do designer (JPK) hoặc người khác đăng (thread DIYRE) | 19:43 | YÊU CẦU BỔ SUNG |
| Cần hướng dẫn dùng/workflow hợp lý cho người dùng kit | [tóm tắt] + 19:43 | YÊU CẦU BỔ SUNG (chưa viết) |

## B. Cách làm việc
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Làm từng bước theo STATE.md, mỗi bước chỉ đọc file liên quan, không đọc cả folder | [tóm tắt] | Preference/Luật |
| Tự kiểm: để làm gì/cho cái gì/chắc chưa/self-verify/có đáng không; kiểm bằng lệnh, không dựa trí nhớ; bị hỏi 'chắc chưa' → đã chạy/chưa chạy/sai | [tóm tắt]; lặp 19:33, 19:39, 19:43, 19:50 | Preference + Ủy quyền |
| Không hỏi thứ thuộc quyền agent ('no more waiting'); chỉ hỏi thứ chỉ user có, gom một chỗ | [tóm tắt] | Ủy quyền + Cần người dùng |
| Thiếu dữ liệu: TỰ tìm kỹ (repo/Project trước, forum designer, thread build, bench người khác, web); không kết luận từ snippet | [tóm tắt] 19:23 'exhaust the internet? không có stage nào à?', 19:43, 19:47, 20:00 | Luật làm + K-A.1 |
| Trả lời ngắn, kết luận trước, không lặp, không tốn token, KHÔNG chạy test vô nghĩa | 19:35, 19:36 | Preference + MIGRATE M3 |
| Không để user phải nhắc lại; không bắt hỏi đi hỏi lại | [tóm tắt] 19:29 | Ủy quyền |
| File lỗi/ghi chú không được 'vứt xó': phải nối vào quy trình | 19:58 | CLAUDE.md mục 4 + Luật làm |
| Dựng bằng Python/gate để AI không tự biên tự diễn | 20:00 | K-A.1 (spec, chưa code) |
| Mọi yêu cầu user phải nằm trong STATE.md (file giao tiếp) | 19:50 | file này + YÊU CẦU BỔ SUNG |

## C. Workflow / công cụ
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Bỏ chia việc theo nhiều chat / coordinator ('vứt đi'); một nguồn thật = git + STATE.md | [tóm tắt] + 19:31 | YÊU CẦU BỔ SUNG |
| Làm theo thư mục link (Cowork + remote control), KHÔNG Claude Code | 19:31, 19:34 | MIGRATE M3 |
| Kit trước, TS500 sau; revise plan cho bớt tốn thời gian | 19:25 | KẾ HOẠCH SỬA + CHỐT |
| Pause task cloud hourly (user ĐÃ pause) | list_triggers 20:05: enabled=false | sửa ở STATE 20:10 |
| Tìm connector khi được bảo; chỉ cài khi cần | 19:47 | AGENT_ERRORS #14 |
| Duyệt hết; file mất mà cần thì dựng lại, nói thẳng | 07/12 13:37 | STATE 3b, AGENT_ERRORS #102 |
| Lệch 0,1 dB bỏ qua ngay, không tốn thời gian; mục 'chưa' nào quan trọng, sót thì làm ngay | 07/12 14:11 | DECISIONS ACCEPT, STATE L45 |
| Đếm số bước còn lại và khoảng cách tới sản phẩm cuối; kiểm L36–L40; revise việc vô nghĩa; không tin nhãn done/verified, kiểm bằng máy; nhìn như head of UAD/Softube | 07/12 14:36 | STATE 3c, 3d |
| Dùng extension / trình duyệt tích hợp / skills để research và mày mò (JPK bench TS500, DIYRE colour bundle): kit đã kích hoạt chưa; lưu state, organize, clean up, sync | 07/12 14:51 | STATE 3d |

## D. Sức khỏe / bối cảnh
| Yêu cầu | Nguồn | STATE |
|---|---|---|
| Đang kiệt sức, lo lắng, tinh thần suy sụp; muốn đi ăn/nghỉ mà việc vẫn chạy | [tóm tắt] + 19:20, 19:38 'im sick of this', 19:47 | Ủy quyền + CHỐT (Bảo vệ user) |
| Khiếu nại/refund đã gửi; lo ảnh hưởng người dùng khác | [tóm tắt] | KHÔNG ghi (không phải việc kỹ thuật) |
| 07/12 15:00 | "Có làm bước diggin, nhưng luật bằng text thì không ăn thua. Đọc phần ép agent browse, cấm bỏ cuộc khi gặp 403, cấm sử dụng snippet" + "Giữ V/FS ra 51,9, hay đặt theo chuẩn mức? … làm sao mà tôi biết được? exhaust the internet" | L50 gate ép browse bằng máy (07/12, test_sources_fetch); V/FS ra 51,9 = hệ số đổi FS→volt của audit, sản phẩm unity ở DRIVE giữa, không đổi âm thanh |

## E. Câu hỏi user hay hỏi (để agent trả lời trước)
Chắc chưa? Xong là xong thế nào? Đã có trong STATE chưa? Đã đọc lại toàn bộ chat chưa? Vì sao agent khác tìm được (bench, measurement) còn bạn không? File viết ra có được dùng không? Giờ tôi phải làm gì?
