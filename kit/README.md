# Gear Mod Kit

Phiên bản: file `VERSION`; lịch sử ở `docs/CHANGELOG.md`. Đây là tài liệu tra lệnh và gate; luật làm việc ở `AGENTS.md`. Kit sống trong plugin/skill gear-mod-kit; Project không chứa kit hay AGENTS. Cần Python 3 + numpy, scipy (WAV), ngspice, g++.

Mod một mạch donor có schematic theo bằng chứng về gear đích, dịch netlist sang DSP, rút gọn CPU có kiểm, ở ngưỡng tai người.
`SOUL.md`: bản đồ linh hồn theo loại mạch, khóa thay linh kiện, dây chuyền tìm mạch/số liệu, câu hỏi "có nghe ra không" trước khi đào.

## Dựng Project (một lần mỗi gear)

1. Chạy một lệnh: `gmk.py init <proj_dir> --name <TênPlugin> --code <Mã4KýTự> --comp-base` (tạo sẵn `DECISIONS.md` có Gate điền sẵn `map/lib/sources`, `sync_map.tsv` (ví dụ đã comment), `sources/manifest.tsv`, `spice/models.lib` = `audio_std.lib` của kit (nhãn `src=` tra sổ kit), `netlist/`, `results/`, và `dsp/` từ `VDL_COMP_DSP_Base_1_0_4` kèm `gmk_dk_runtime.h`).
2. Golden netlist xong: `gmk.py lock netlist/<MÁY>_R1.net`.

## Mở mỗi chat bằng một dòng

| Gõ | Agent làm | Bạn làm |
|---|---|---|
| `ROLE: HW · Mở đầu · đích X, donor Y` | Golden netlist, gap map, sound brief, đích đo | Duyệt một lần |
| `ROLE: HW · <block>` | Tính tay → `ac --sens` → `ac` trước/sau → `ear` → `lock` | Duyệt chỉ khi đổi cấu trúc |
| `ROLE: DSP · 4a` | Dịch netlist (`net::`), FR DSP vs `ac`, render | Nghe |
| `ROLE: DSP · 4b` | Rút gọn CPU: trùng bit → dưới ngưỡng → ABX → xin duyệt | Duyệt bậc "nghe ra" |

## Lệnh

```
gmk.py check [--root P] [--decisions F] [--release]   # gate + handoff; dán khối này đầu câu trả lời. FAIL = chưa xong
                                            # --release: thêm cấm PROXY, PLACEHOLDER, thiếu dsp:, ô <…> ở block cuối
gmk.py lock <net> [--name R3]               # block PASS: audit, ghi sha + bảng thay đổi sinh từ diff vào sổ
gmk.py ac <net> --in A --out B [--map sync_map.tsv] [--set SW1=HI,SW4?30=HI,P1=0.5] [--close D1:A-K] [--csv f.csv] [--sens 5%]
                                            # --map: biến áp ghép (REF_LM, _DCR_P/S, _K) giống spice; không --map = lý tưởng như cũ
gmk.py spice op|thd|ac <net> --models spice/models.lib --map sync_map.tsv [--set ..] [--load OUT_P,OUT_N=24k] --in A,B --out C,D [--f 20 | --f 10:40000:48 cho ac] [--levels 0,10,20] [--ppc 256] [--csv thd.csv]
gmk.py ear a.csv b.csv | a.wav b.wav [--null -90] [--align] [--abs-gain] [--ch N] | --thd a.wav b.wav   (> ear_x.txt để trích)
                                            # --align bù trễ + gain (capture); --abs-gain chấm cả gain (cùng kích thích, cùng đơn vị)
                                            # csv FR, hoặc csv quét THD (spice thd / bảng đích in_dbu,thd_pct|thd_max_pct)
gmk.py dk fr|ir <net> --in A --out B [--map sync_map.tsv] [--set ..] [--fs 48000] [--os 4] [--csv f.csv] [--wav ir.wav]
                                            # DK tuyến tính từ netlist: H(z) tự kiểm với ac (song tuyến), ir = đệ quy thời gian
gmk.py dk match models.lib matched.lib       # card chỉ giữ tham số DC dk dùng (in phần bỏ = trục b)
gmk.py dk op|thd <net> --models matched.lib --map sync_map.tsv [--set ..] [--load A,B=24k] [--rs 150] --in A,B --out C,D [--at N1,N2] [--f 1000] [--levels ..] [--ppc auto] [--core on|off] [--linearize REF*]
                                            # csv giống spice thd; in Newton (vòng, không hội tụ), nút thả nổi DC, cond sau cân bằng
gmk.py dk fit <net> --models matched.lib --map sync_map.tsv --in A,B --out C,D --param T1_SAT --target target.csv [--csv out.csv]
                                            # fit một tham số *_SAT theo dòng đầu target.csv, các dòng sau để kiểm
gmk.py dk bridge <net> --models lib --map m --in A --out B --outdir dsp --name ns [--set ..|--config ..]
                                            # <ns>_dk.h + CompModel.h cho VDL_COMP_DSP_Base: 1.0 FS = 1 V, pot = vị trí --set
                                            # (setPot), grDb = gain tín hiệu nhỏ @1 kHz − RMS ra/vào; ModelTargets nối ở S4
gmk.py dk emit <net> --models matched.lib --map sync_map.tsv --config NAME=SET[;..] --name ns --outdir DIR --in A,B --out C,D [--load ..] [--rs ..]
                                            # sinh DIR/<ns>_dk.h + DIR/gmk_dk_runtime.h; header ghi sha netlist + models + map (check bắt STALE)
gmk.py abx make A.wav B.wav abx/ ; gmk.py abx score abx/ ABBA...
gen_consts.py <net> <out.h> --board MAIN --name R2
gmk.py sources init|add|check [--root P]   # WP1 sổ nguồn (sources/manifest.tsv): hash file, url=UNVERIFIED
fit_curve.py diode|zener|bjt|jfet|triode <data.csv> --name P --src ID [--pol N|P] [--verify-spice]   # fit .MODEL + nhãn nguồn
gmk.py init <dir> [--name N --code C --comp-base]  # dựng Project + VDL_COMP_DSP_Base -> dsp/
gmk.py audit-diff <net> --models lib --map m --in A --out B [--levels -10,0,10]   # Lớp 1: dk vs ngspice (OP, FR, THD)
gmk.py audit-mutate <net> [--board B]       # Lớp 2: Mutation Testing 20 ca bắt buộc FAIL đúng ref/node
gmk.py curve-check <lib> <MODEL> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P] [--max-err 10]   # Lớp 3 (BJT: Ic + hFE)
gmk.py dk verify-cpp <net> ... [--set ..|--config ..] [--fs 48000 --os 4] [--oracle-spice] [--oracle-wav cap.wav] [--outdir DIR]
                                            # Lớp 4: C++ -Werror null ≤ −120 dB vs Python DK; --oracle-spice: gain ≤ 0.05 dB, H2..H7
                                            # ≤ 0.2 dB hoặc phần dư ≤ −70 dBc vs ngspice (cùng cửa sổ chu kỳ 11–15)
gmk.py import-cir <in.cir> <out.net> [--map m.tsv]     # chuyển SPICE .cir sang .net
gmk.py audit-4b <net> ... (--dsp <dsp> [--params JSON] | --product <w1.wav,..>) --levels <d1,..> [--null -60]   # 4b vs 4a Oracle (8x): null, gain tuyệt đối, THD; --dsp render qua Engine plugin, bù PDC
gmk.py bom-diff <net> <BOM.csv> --board B [--allow [B.]REF:NET=BOM,..] [--ignore REF,..]    # S1 netlist vs BOM
gmk.py wire-diff <net> <groups.txt> --board B [--pins PINS.csv] [--modes MODES.tsv]          # S1 netlist vs nhóm dây schematic
gmk.py op-compare <net> <tp.tsv> --mode dk|spice --models lib --map m [--tol 0.1]            # S1 điểm DC vs test point
gmk.py dk gr | spice gr <net> --models lib --map m --in A --out B [--lo -30 --hi 0 --atk .. --rel ..]   # compressor: gr_ss, tau63
gmk.py selftest
```

`check` chỉ FAIL ở thứ máy kiểm được: kit MANIFEST, netlist = dòng cuối sổ, audit cấu trúc, check_sync (SHADOW), file trích trong block cuối (có thật, làm trên netlist trong sổ). Ô `<…>` chưa điền hiện ở CHƯA LÀM.
Fixture: dòng `sync_map.tsv` với biểu thức `-` và cột 5 = số (rail đặt tên như node; `T1_LM` Lm mỗi cuộn sơ cấp, `T1_DCR_P`/`_S`, `T1_K`). `check` in dòng `fixture` đếm PLACEHOLDER/PROXY/UNVERIFIED.
Model SPICE & Sổ nguồn (WP1): nhãn `* gmk: VERIFIED|UNVERIFIED|PROXY src=<id>`; khi có `sources/manifest.tsv` (hoặc `sources:` ở Gate), `check` kiểm `id` tồn tại, `sha256` khớp file, `VERIFIED` bắt buộc `kind=file` + có `page`,. Không đóng gói `sources/` vào bản phát hành. Nhãn nằm ngay trên mỗi `.model`/`.subckt`; `lib:` trong Gate cho `check` đếm theo nhãn; `spice`/`dk` FAIL khi model đang dùng thiếu nhãn hoặc `src=`; `dk match` giữ nhãn.
check_sync: mảng sinh bằng script bọc `// gmk:off <lý do>` … `// gmk:on`.

## Chuyển Project cũ sang v0.5 (một lần, vì định dạng sổ đổi)

1. Xoá `AGENTS.md` và thư mục kit khỏi Project; Project instructions: `Dùng plugin gear-mod-kit`.
2. Bảng Netlist: thêm cột File (đường dẫn `.net`) cho ít nhất dòng cuối; hoặc giữ `netlist:` trong `## Gate`.
3. REPORT cũ giữ làm lịch sử; block mới ghi trong sổ qua `lock`. Gộp GAPMAP vào mục `Gap map` khi tiện, không bắt buộc.
4. `gmk.py check`. Từ v0.5 trở đi, nâng kit = cài plugin mới. v0.6–0.7 không đổi định dạng sổ hay netlist; cột 5 của `sync_map.tsv` là tùy chọn.

Sửa tool: đổi `VERSION`, `.claude-plugin/plugin.json` (version + description), dòng 1 của `kit/AGENTS.md`, `README.md`, `docs/HANDOFF.md`, `SKILL.md` → `gmk.py selftest` → `gmk.py version --write`.
