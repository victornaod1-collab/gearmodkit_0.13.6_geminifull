#!/usr/bin/env python3
"""Download missing WP1 primary datasheet PDFs into kit/tools/sources/ on Windows/desktop."""
import os, subprocess, sys, urllib.request
from pathlib import Path

SOURCES = [
    ("ds_onsemi_bat54", "BAT54-D.pdf", "p.4", "https://www.onsemi.com/download/data-sheet/pdf/bat54-d.pdf"),
    ("ds_onsemi_mbr0520l", "MBR0520L-D.pdf", "p.4", "https://www.onsemi.com/download/data-sheet/pdf/mbr0520l-d.pdf"),
    ("ds_onsemi_2n5089", "2N5088-5089-D.pdf", "p.3", "https://www.onsemi.com/pdf/datasheet/2n5088-d.pdf"),
    ("ds_onsemi_2n5087", "2N5087-D.pdf", "p.3", "https://www.onsemi.com/download/data-sheet/pdf/2n5087-d.pdf"),
    ("ds_onsemi_2n4401", "2N4401-D.pdf", "p.6", "https://www.onsemi.com/download/data-sheet/pdf/2n4401-d.pdf"),
    ("ds_onsemi_2n4403", "2N4403-D.pdf", "p.3", "https://www.onsemi.com/download/data-sheet/pdf/2n4403-d.pdf"),
    ("ds_onsemi_2n3055", "2N3055-D.pdf", "p.2", "https://www.onsemi.com/download/data-sheet/pdf/2n3055-d.pdf"),
    ("ds_onsemi_2n3819", "2N3819-D.pdf", "p.3", "https://www.onsemi.com/download/data-sheet/pdf/2n3819-d.pdf"),
    ("ds_vishay_2n4416", "2N4416-Vishay.pdf", "p.4", "https://www.farnell.com/datasheets/39775.pdf"),
    ("ds_central_2n4393", "2N4393-Central.PDF", "p.1", "https://my.centralsemi.com/datasheets/2n4391-4393.PDF"),
    ("ds_central_2n5114", "2N5114-Central.PDF", "p.1", "https://makerselectronics.com/wp-content/uploads/2025/09/2N5114.pdf"),
    ("ds_fairchild_2n5486", "2N5486-Fairchild.pdf", "p.3", "https://www.electrokit.com/upload/product/40325/40325485/2N5486.pdf"),
    ("ds_central_2n5484", "2N5484-5486.PDF", "p.1", "https://www.mouser.com/datasheet/2/68/central%20semiconductor_2n5484-5486-1159865.pdf"),
    ("ds_onsemi_2n5460", "2N5460-D.pdf", "p.3-4", "https://www.onsemi.com/download/data-sheet/pdf/2n5460-d.pdf"),
    ("onsemi_2n6488_2n6487d", "2N6487-D.pdf", "p.2", "https://www.onsemi.com/download/data-sheet/pdf/2n6487-d.pdf"),
    ("ti_tl072_slos080w", "tl071.pdf", "p.1", "https://www.ti.com/lit/ds/symlink/tl071.pdf"),
    ("ti_lm4562_snas326k", "lm4562.pdf", "p.1", "https://www.ti.com/lit/ds/symlink/lm4562.pdf"),
]

def main():
    root = Path(__file__).resolve().parent
    src_dir = root / "sources"
    src_dir.mkdir(exist_ok=True)
    hdr = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0.0.0 Safari/537.36"}
    for sid, fname, page, url in SOURCES:
        dest = src_dir / fname
        if dest.exists() and dest.stat().st_size > 1000:
            print(f"SKIP {fname} (already exists)")
        else:
            try:
                req = urllib.request.Request(url, headers=hdr)
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = r.read()
                if not data.startswith(b'%PDF'): raise ValueError('Not a PDF (bot-block/HTML)')
                dest.write_bytes(data)
                print(f"OK   {fname} ({dest.stat().st_size} B)")
            except Exception as e:
                print(f"FAIL {fname}: {e} -> open in browser: {url}")
                continue
        subprocess.run([sys.executable, "-I", str(root / "gmk.py"), "sources", "add", sid, str(dest), "--page", page, "--root", str(root)], check=False)

if __name__ == "__main__":
    main()
