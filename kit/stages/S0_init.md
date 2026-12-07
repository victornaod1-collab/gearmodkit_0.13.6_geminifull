# S0 — Khởi tạo Project & Bản đồ linh hồn (`ROLE: HW · Mở đầu`)

## Vào
- Yêu cầu gear đích + phạm vi đo/âm thanh.

## Bước
1. Dựng Project một lệnh:
   `python3 -I <kit>/tools/gmk.py init <Project> --name <Tên> --code <Mã4KýTự> --comp-base`
   (tạo `DECISIONS.md`, `sync_map.tsv`, `sources/manifest.tsv`, `netlist/`, `spice/`, `results/`, `dsp/`). Không copy `AGENTS.md` hay `kit/tools/` vào Project.
2. Viết Sound Brief 5 dòng (transient, dải tần, hài chẵn/lẻ, headroom `0 VU`, đặc tính nén) cạnh đích đo trong `DECISIONS.md`.
3. Lập **Bản đồ linh hồn** (`SOUL.md` §1) **trước** bảng Gap.
4. Chọn donor có schematic; đăng ký mọi tài liệu sơ cấp tải về:
   `python3 -I <kit>/tools/gmk.py sources add <id> <file> --page <N> --note "<mô tả>" --root <Project>`
5. Kiểm: `python3 -I <kit>/tools/gmk.py sources check --root <Project>`

## Ra
- `DECISIONS.md` có Sound Brief, Bản đồ linh hồn; `sources/manifest.tsv` hợp lệ (`VERIFIED` bắt buộc `kind=file` + có `page`; `url` tối đa `UNVERIFIED`).

## Cấm
- Không viết DSP hay tối ưu CPU ở stage này.
- Không bịa trị số hoặc `.model` từ trí nhớ; thiếu nguồn ghi vào `## Gap`.
- Không gắn `VERIFIED` cho link web chưa có file PDF/capture đối chiếu.

## Xử lý kẹt
- Web chặn (403/000): máy chạy thang SOUL §5: `gmk.py sources fetch <class> <url> --quote "câu nguyên văn"` (direct→UA browser→Wayback). BLOCKED thì mở browser: `sources attach <class> <url> --text F --shot PNG --quote "…"`. Audit từ chối tool=WebFetch/manual (L50).
- Thiếu số liệu linh kiện: sang S1, kiểm độ nhạy bằng `ac --sens` / `spice thd` + `ear` trước khi đào.
