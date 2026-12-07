#!/usr/bin/env python3
"""fit_curve.py — Fit & ngspice-verify semiconductor/tube .MODEL cards from datasheet/measured CSV (Gear Mod Kit).

usage:
  python3 -I fit_curve.py diode  <data.csv> --name D_NAME --src SRC_ID [--t 27] [--verify-spice]
  python3 -I fit_curve.py zener  <data.csv> --name Z_NAME --src SRC_ID [--t 27] [--verify-spice]
  python3 -I fit_curve.py bjt    <data.csv> --name Q_NAME --src SRC_ID [--pol N|P] [--t 27] [--verify-spice]
  python3 -I fit_curve.py jfet   <data.csv> --name J_NAME --src SRC_ID [--pol N|P] [--verify-spice]
  python3 -I fit_curve.py triode <data.csv> --name T_NAME --src SRC_ID [--verify-spice]
  python3 -I fit_curve.py verify <models.lib> <MODEL_NAME> <data.csv> --kind diode|zener|bjt|jfet|triode [--pol N|P] [--t 27]

CSV columns (header/comments ignored):
  diode / zener: v_v, i_a               (zener includes negative V/I points for breakdown)
  bjt          : vbe_v, vce_v, ic_a, ib_a  (3 cols vbe,vce,ic also accepted if ib_a omitted)
  jfet         : vgs_v, vds_v, id_a
  triode       : vg_v, va_v, ia_a
"""
import math, os, shutil, subprocess, sys, tempfile
import numpy as np
from scipy.optimize import least_squares

VT_27 = 1.38064852e-23 / 1.6021766208e-19 * 300.15


def _read_csv(path, min_cols, max_cols=None):
    rows = []
    for l in open(path, encoding='utf8'):
        l = l.strip()
        if not l or l.startswith('#') or l[0].isalpha():
            continue
        parts = [x.strip() for x in l.split(',')]
        if len(parts) < min_cols:
            continue
        c = [float(x) for x in parts[:(max_cols or min_cols)]]
        rows.append(c)
    if not rows:
        sys.exit(f'FAIL {path}: no numeric rows found')
    nc = min(len(r) for r in rows)
    return np.array([r[:nc] for r in rows], dtype=float)


def _diode_iv(v, is_, n, rs, bv=0.0, ibv=1e-3, vt=VT_27):
    out = np.empty_like(v, dtype=float)
    for idx, vv in enumerate(v):
        x = max(min(vv, 1.0), -bv if bv > 0 else -10.0)
        for _ in range(60):
            ef = math.exp(min(x / (n * vt), 200.0))
            ik = is_ * (ef - 1.0)
            gk = is_ * ef / (n * vt)
            if bv > 0.0:
                er = math.exp(min(-(x + bv) / (n * vt), 200.0))
                er0 = math.exp(max(-bv / (n * vt), -200.0))
                ik -= ibv * (er - er0)
                gk += ibv * er / (n * vt)
            f = ik * rs + x - vv
            df = gk * rs + 1.0
            dx = -f / df
            if abs(dx) > 0.2:
                dx = math.copysign(0.2, dx)
            x += dx
            if abs(dx) < 1e-12:
                break
        ef = math.exp(min(x / (n * vt), 200.0))
        ik = is_ * (ef - 1.0)
        if bv > 0.0:
            ik -= ibv * (math.exp(min(-(x + bv) / (n * vt), 200.0)) - math.exp(max(-bv / (n * vt), -200.0)))
        out[idx] = ik
    return out


def fit_diode(v, i_meas, vt=VT_27):
    def res(p):
        is_, n, rs = 10.0 ** p[0], p[1], p[2]
        i_pred = _diode_iv(v, is_, n, rs, 0.0, 1e-3, vt)
        return np.log10(np.maximum(i_pred, 1e-18)) - np.log10(np.maximum(i_meas, 1e-18))

    r = least_squares(res, [-9.0, 1.5, 0.5], bounds=([-16.0, 0.5, 0.0], [-2.0, 5.0, 100.0]))
    is_, n, rs = 10.0 ** r.x[0], r.x[1], r.x[2]
    i_pred = _diode_iv(v, is_, n, rs, 0.0, 1e-3, vt)
    rel = np.max(np.abs(i_pred - i_meas) / np.maximum(np.abs(i_meas), 1e-12)) * 100.0
    return dict(IS=is_, N=n, RS=rs, max_rel_pct=rel)


def fit_zener(v, i_meas, vt=VT_27):
    neg_v = v[v < 0]
    bv0 = float(-np.median(neg_v)) if len(neg_v) else 5.0
    bv0 = max(1.0, min(bv0, 100.0))

    def res(p):
        is_, n, rs, bv, ibv = 10.0 ** p[0], p[1], p[2], p[3], 10.0 ** p[4]
        i_pred = _diode_iv(v, is_, n, rs, bv, ibv, vt)
        s_pred = np.sign(i_pred) * np.log1p(np.abs(i_pred) * 1e12)
        s_meas = np.sign(i_meas) * np.log1p(np.abs(i_meas) * 1e12)
        return s_pred - s_meas

    r = least_squares(res, [-11.0, 1.5, 1.0, bv0, -2.5],
                      bounds=([-16.0, 0.5, 0.0, 0.8, -6.0], [-4.0, 5.0, 100.0, 200.0, 0.0]))
    is_, n, rs, bv, ibv = 10.0 ** r.x[0], r.x[1], r.x[2], r.x[3], 10.0 ** r.x[4]
    i_pred = _diode_iv(v, is_, n, rs, bv, ibv, vt)
    rel = np.max(np.abs(i_pred - i_meas) / np.maximum(np.abs(i_meas), 1e-9)) * 100.0
    return dict(IS=is_, N=n, RS=rs, BV=bv, IBV=ibv, max_rel_pct=rel)


def fit_bjt(vbe, vce, ic_meas, ib_meas=None, pol='N', vt=VT_27):
    sgn = 1.0 if (pol.upper() == 'N' or np.all(vce > 0)) else -1.0
    vb, vc, icm = sgn * vbe, sgn * vce, np.abs(ic_meas)
    ibm = np.abs(ib_meas) if ib_meas is not None else None

    has_multi_vce = float(np.ptp(vc)) >= 0.5
    use_ise = ibm is not None and len(vb) >= 5
    def pred(p):
        is_, bf = 10.0 ** p[0], p[1]
        vaf = p[2] if has_multi_vce else 100.0
        ikf, nf = 10.0 ** p[3], p[4]
        rb, re = p[5], p[6]
        ise = (10.0 ** p[7]) if use_ise else 0.0
        ne = p[8] if use_ise else 1.5
        ic_out = np.empty_like(vb)
        ib_out = np.empty_like(vb)
        for idx, (vbe_t, vce_t) in enumerate(zip(vb, vc)):
            v_int = min(max(vbe_t, 0.1), 1.1)
            for _ in range(40):
                ef = math.exp(min(v_int / (nf * vt), 200.0))
                cbe = is_ * (ef - 1.0)
                gbe = is_ * ef / (nf * vt)
                if ise > 0.0:
                    en = math.exp(min(v_int / (ne * vt), 200.0))
                    cben = ise * (en - 1.0)
                    gben = ise * en / (ne * vt)
                else:
                    cben = gben = 0.0
                vbc_t = v_int - vce_t
                q1 = 1.0 / max(1.0 - vbc_t / vaf, 0.05)
                q2 = cbe / ikf
                sq = math.sqrt(max(1.0 + 4.0 * q2, 1e-30))
                qb = q1 * (1.0 + sq) * 0.5
                ic_i = cbe / qb
                ib_i = cbe / bf + cben
                f = v_int + ib_i * rb + (ic_i + ib_i) * re - vbe_t
                dic = gbe / qb
                dib = gbe / bf + gben
                df = 1.0 + dib * rb + (dic + dib) * re
                dx = -f / df
                if abs(dx) > 0.1:
                    dx = math.copysign(0.1, dx)
                v_int += dx
                if abs(dx) < 1e-11:
                    break
            ef = math.exp(min(v_int / (nf * vt), 200.0))
            cbe = is_ * (ef - 1.0)
            cben = ise * (math.exp(min(v_int / (ne * vt), 200.0)) - 1.0) if ise > 0.0 else 0.0
            q1 = 1.0 / max(1.0 - (v_int - vce_t) / vaf, 0.05)
            qb = q1 * (1.0 + math.sqrt(max(1.0 + 4.0 * cbe / ikf, 1e-30))) * 0.5
            ic_out[idx] = cbe / qb
            ib_out[idx] = cbe / bf + cben
        return ic_out, ib_out

    def res(p):
        icp, ibp = pred(p)
        err = list((np.log10(np.maximum(icp, 1e-15)) - np.log10(np.maximum(icm, 1e-15))))
        if ibm is not None:
            err += list((np.log10(np.maximum(ibp, 1e-15)) - np.log10(np.maximum(ibm, 1e-15))))
        return np.array(err)

    vaf_lo, vaf_hi = (20.0, 1000.0) if has_multi_vce else (99.99, 100.01)
    p0 = [-14.0, 200.0, 100.0, -1.0, 1.0, 10.0, 0.5] + ([-13.0, 1.5] if use_ise else [])
    blo = [-18.0, 10.0, vaf_lo, -4.0, 0.98, 0.05, 0.005] + ([-18.0, 1.1] if use_ise else [])
    bhi = [-9.0, 2000.0, vaf_hi, 1.301, 2.0, 500.0, 20.0] + ([-8.0, 3.0] if use_ise else [])
    r = least_squares(res, p0, bounds=(blo, bhi), x_scale='jac')
    is_, bf = 10.0 ** r.x[0], r.x[1]
    vaf = r.x[2] if has_multi_vce else 100.0
    ikf, nf, rb, re = 10.0 ** r.x[3], r.x[4], r.x[5], r.x[6]
    ise, ne = (10.0 ** r.x[7], r.x[8]) if use_ise else (0.0, 1.5)
    icp, _ = pred(r.x)
    rel = np.max(np.abs(icp - icm) / np.maximum(icm, 1e-12)) * 100.0
    return dict(IS=is_, BF=bf, VAF=vaf, IKF=ikf, NF=nf, RB=rb, RE=re, ISE=ise, NE=ne, max_rel_pct=rel)


def fit_jfet(vgs, vds, id_meas, pol='N'):
    if pol.upper() == 'P':                                             # N-equivalent frame; accepts signed or positive-magnitude CSV
        vg, vd = np.where(vds > 0, -np.abs(vgs), -vgs), np.abs(vds)
    else:
        vg, vd = vgs, vds
    im = np.abs(id_meas)

    has_multi_vds = float(np.ptp(vd)) >= 0.5
    def pred(p):
        vto, beta = p[0], 10.0 ** p[1]
        lam = p[2] if has_multi_vds else 0.01
        vgt = vg - vto
        out = np.zeros_like(vd)
        for idx, (u, d) in enumerate(zip(vgt, vd)):
            if u <= 0:
                out[idx] = 0.0
            elif d < u:
                out[idx] = beta * (2 * u - d) * d * (1 + lam * d)
            else:
                out[idx] = beta * u * u * (1 + lam * d)
        return out

    lam0, lam_lo, lam_hi = (0.002, 0.0, 0.2) if has_multi_vds else (0.01, 0.00999, 0.01001)
    r = least_squares(lambda p: (pred(p) - im) / np.maximum(im, 1e-6),
                      [-2.0, -3.0, lam0], bounds=([-12.0, -6.0, lam_lo], [-0.1, -1.0, lam_hi]))
    vto, beta = r.x[0], 10.0 ** r.x[1]
    lam = r.x[2] if has_multi_vds else 0.01
    rel = np.max(np.abs(pred(r.x) - im) / np.maximum(im, 1e-9)) * 100.0
    return dict(VTO=vto, BETA=beta, LAMBDA=lam, max_rel_pct=rel)


def fit_triode(vg, va, ia_meas):
    def pred(p):
        mu, ex, kg1, kp, kvb = p
        e1 = (va / kp) * np.log1p(np.exp(np.clip(kp * (1.0 / mu + vg / np.sqrt(kvb + va * va)), -50.0, 50.0)))
        return np.where(e1 > 0, (np.maximum(e1, 0.0) ** ex) / kg1 * 2.0, 0.0)

    r = least_squares(lambda p: (pred(p) - ia_meas) / np.maximum(ia_meas, 1e-5),
                      [90.0, 1.4, 1000.0, 600.0, 300.0],
                      bounds=([5.0, 1.0, 10.0, 50.0, 10.0], [200.0, 2.5, 50000.0, 5000.0, 5000.0]))
    mu, ex, kg1, kp, kvb = r.x
    rel = np.max(np.abs(pred(r.x) - ia_meas) / np.maximum(ia_meas, 1e-9)) * 100.0
    return dict(MU=mu, EX=ex, KG1=kg1, KP=kp, KVB=kvb, max_rel_pct=rel)


def verify_with_ngspice(kind, model_card, model_name, data, pol='N', temp_c=27.0, max_err=None):
    """Run ngspice at every row of data and print raw comparison table against datasheet CSV."""
    if not shutil.which('ngspice'):
        print('# NOT RUN: ngspice not installed')
        return
    td = tempfile.mkdtemp(prefix='gmk_curve_')
    try:
        rows_out = []
        for idx, row in enumerate(data):
            cir = os.path.join(td, f'p{idx}.cir')
            if kind in ('diode', 'zener'):
                vv, im = row[0], row[1]
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nV1 a 0 {vv:g}\nD1 a 0 {model_name}\n.control\nop\nprint -i(V1)\n.endc\n.end\n"
                pt_lbl = f'V={vv:g}V'
                meas = im
            elif kind == 'bjt':
                vbe, vce, icm = row[0], row[1], row[2]
                ibm = row[3] if len(row) >= 4 else None
                if pol.upper() == 'P' and vce > 0:
                    vbe, vce, icm = -abs(vbe), -abs(vce), -abs(icm)
                    if ibm is not None:
                        ibm = -abs(ibm)
                pr_cmd = "print -i(VC)\nprint -i(VB)" if ibm is not None else "print -i(VC)"
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nVB b 0 {vbe:g}\nVC c 0 {vce:g}\nQ1 c b 0 {model_name}\n.control\nop\n{pr_cmd}\n.endc\n.end\n"
                pt_lbl = f'Vbe={vbe:g},Vce={vce:g}'
                meas = icm
            elif kind == 'jfet':
                vgs, vds, idm = row[0], row[1], row[2]
                if pol.upper() == 'P' and vds > 0:
                    vgs, vds, idm = abs(vgs), -abs(vds), -abs(idm)
                deck = f"* verify\n.option tnom={temp_c:g}\n.temp {temp_c:g}\n{model_card}\nVG g 0 {vgs:g}\nVD d 0 {vds:g}\nJ1 d g 0 {model_name}\n.control\nop\nprint -i(VD)\n.endc\n.end\n"
                pt_lbl = f'Vgs={vgs:g},Vds={vds:g}'
                meas = idm
            else:
                vg, va, iam = row[0], row[1], row[2]
                # Koren triode evaluated via B-source matching spice_deck
                import dk as _dk
                lib_p = os.path.join(td, 't.lib')
                open(lib_p, 'w').write(model_card + '\n')
                cards = _dk.parse_models(lib_p)
                tp = dict(_dk.TRIODE_DEF); tp.update(cards[model_name.upper()][1])
                b_expr = f'(V(p,0) > 0) ? (2/{tp["KG1"]:g})*pwr(max((V(p,0)/{tp["KP"]:g})*ln(1+exp(min({tp["KP"]:g}*(1/{tp["MU"]:g}+V(g,0)/sqrt({tp["KVB"]:g}+V(p,0)*V(p,0))),50))),0),{tp["EX"]:g}) : 0'
                deck = f"* verify\nVG g 0 {vg:g}\nVP p 0 {va:g}\nB1 p 0 I={{{b_expr}}}\n.control\nop\nprint -i(VP)\n.endc\n.end\n"
                pt_lbl = f'Vg={vg:g},Va={va:g}'
                meas = iam
            open(cir, 'w').write(deck)
            r = subprocess.run(['ngspice', '-b', cir], capture_output=True, text=True, cwd=td)
            val, ib_val = None, None
            for l in r.stdout.splitlines():
                ll = l.lower()
                if '=' in l and ('i(' in ll or 'v1' in ll or 'vc' in ll or 'vd' in ll or 'vp' in ll or 'vb' in ll):
                    try:
                        num = float(l.split('=')[-1].strip())
                    except ValueError:
                        continue
                    if 'vb' in ll and ib_val is None:
                        ib_val = num
                    elif val is None:
                        val = num
            has_hfe = (kind == 'bjt' and len(row) >= 4 and abs(row[3]) > 0)
            if val is None or (has_hfe and ib_val is None):
                rows_out.append((pt_lbl, meas, float('nan'), float('nan'), float('nan'), None))
            else:
                abs_e = val - meas
                rel_e = abs(abs_e) / max(abs(meas), 1e-12) * 100.0
                hfe_info = None
                if has_hfe:
                    hfe_ds = abs(meas / row[3])
                    hfe_sp = abs(val / ib_val) if abs(ib_val) > 1e-18 else float('nan')
                    hfe_re = abs(hfe_sp - hfe_ds) / max(hfe_ds, 1e-12) * 100.0 if not math.isnan(hfe_sp) else float('nan')
                    hfe_info = (hfe_ds, hfe_sp, hfe_re)
                rows_out.append((pt_lbl, meas, val, abs_e, rel_e, hfe_info))
        has_any_hfe = any(r[5] is not None for r in rows_out)
        print(f'\n# ngspice verification: {model_name} ({kind}, {len(rows_out)} points)')
        hdr = f'{"Point":22s} {"Datasheet":>12s} {"ngspice":>12s} {"Delta":>12s} {"Rel%":>8s}'
        if has_any_hfe:
            hdr += f' {"hFE_ds":>8s} {"hFE_sp":>8s} {"hFE_Rel%":>9s}'
        print(hdr)
        for pt_lbl, meas, val, ae, re_, hi in rows_out:
            line = f'{pt_lbl:22s} {meas:12.4e} {val:12.4e} {ae:+12.4e} {re_:7.2f}%'
            if hi is not None:
                line += f' {hi[0]:8.1f} {hi[1]:8.1f} {hi[2]:8.2f}%'
            print(line)
        finite_rels = [r[4] for r in rows_out if not math.isnan(r[4])]
        if len(finite_rels) != len(rows_out) or not rows_out:
            print(f'FAIL curve-check: ngspice returned no value at {len(rows_out) - len(finite_rels)}/{len(rows_out)} points')
            return False
        med = float(np.median(finite_rels))
        print(f'# max_rel_err = {max(finite_rels):.2f}% | median_rel_err = {med:.2f}%')
        hfe_med = None
        if has_any_hfe:
            hfe_rels = [r[5][2] for r in rows_out if r[5] is not None and not math.isnan(r[5][2])]
            if len(hfe_rels) != len(rows_out):
                print(f'FAIL curve-check: ngspice returned no hFE at {len(rows_out) - len(hfe_rels)}/{len(rows_out)} points')
                return False
            hfe_med = float(np.median(hfe_rels))
            print(f'# hFE: max_rel_err = {max(hfe_rels):.2f}% | median_rel_err = {hfe_med:.2f}%')
        if max_err is not None and (med > max_err or (hfe_med is not None and hfe_med > max_err)):
            if med > max_err:
                print(f'FAIL curve-check: median_rel_err {med:.2f}% > --max-err {max_err:g}%')
            if hfe_med is not None and hfe_med > max_err:
                print(f'FAIL curve-check: hFE median_rel_err {hfe_med:.2f}% > --max-err {max_err:g}%')
            return False
        return True
    finally:
        shutil.rmtree(td, ignore_errors=True)


def main():
    a = sys.argv[1:]
    if len(a) < 2 or a[0] not in ('diode', 'zener', 'bjt', 'jfet', 'triode', 'verify'):
        sys.exit(__doc__)
    mode = a[0]
    verify_sp = '--verify-spice' in a
    a = [x for x in a if x != '--verify-spice']
    opt = {'--name': 'PART', '--src': 'MISSING_SRC', '--t': '27', '--pol': 'N', '--kind': 'diode', '--max-err': None}
    pos = []
    i = 1
    while i < len(a):
        if a[i] in opt and i + 1 < len(a):
            opt[a[i]] = a[i + 1]; i += 2
        else:
            pos.append(a[i]); i += 1
    if mode == 'verify':
        if len(pos) != 3:
            sys.exit(__doc__)
        lib_p, mname, csv_p = pos
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import dk as _dk
        cards = _dk.parse_models(lib_p)
        if mname.upper() not in cards:
            sys.exit(f'FAIL {mname} not found in {lib_p}')
        kind_m, p_m = cards[mname.upper()]
        card_str, _ = _dk.matched_card(mname.upper(), kind_m, p_m)
        k_arg = opt['--kind']
        d = _read_csv(csv_p, 2 if k_arg in ('diode', 'zener') else 3, 4 if k_arg == 'bjt' else None)
        me = float(opt['--max-err']) if opt['--max-err'] is not None else None
        res = verify_with_ngspice(k_arg, card_str, mname.upper(), d, opt['--pol'], float(opt['--t']), me)
        if res is None: sys.exit(2)                          # NOT RUN is not a pass
        if res is False: sys.exit(1)
        return

    if not pos:
        sys.exit(__doc__)
    csv_p = pos[0]
    vt = 1.38064852e-23 / 1.6021766208e-19 * (float(opt['--t']) + 273.15)
    if mode == 'diode':
        d = _read_csv(csv_p, 2)
        res = fit_diode(d[:, 0], d[:, 1], vt)
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={d[:,0].min():g}-{d[:,0].max():g}V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} D (IS={res['IS']:.4e} N={res['N']:.4f} RS={res['RS']:.4g})"
        print(card)
    elif mode == 'zener':
        d = _read_csv(csv_p, 2)
        res = fit_zener(d[:, 0], d[:, 1], vt)
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range={d[:,0].min():g}..{d[:,0].max():g}V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} D (IS={res['IS']:.4e} N={res['N']:.4f} RS={res['RS']:.4g} BV={res['BV']:.4g} IBV={res['IBV']:.4e})"
        print(card)
    elif mode == 'bjt':
        d = _read_csv(csv_p, 3, 4)
        ib = d[:, 3] if d.shape[1] >= 4 else None
        res = fit_bjt(d[:, 0], d[:, 1], d[:, 2], ib, opt['--pol'], vt)
        typ = 'NPN' if opt['--pol'].upper() == 'N' else 'PNP'
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Vbe[{d[:,0].min():g},{d[:,0].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        ise_s = f" ISE={res['ISE']:.4e} NE={res['NE']:.4f}" if res.get('ISE', 0.0) > 0.0 else ""
        card = (f".MODEL {opt['--name']} {typ} (IS={res['IS']:.4e} BF={res['BF']:.4g} VAF={res['VAF']:.4g} "
                f"IKF={res['IKF']:.4e} NF={res['NF']:.4f} RB={res['RB']:.4g} RE={res['RE']:.4g}{ise_s})")
        print(card)
    elif mode == 'jfet':
        d = _read_csv(csv_p, 3)
        res = fit_jfet(d[:, 0], d[:, 1], d[:, 2], opt['--pol'])
        typ = 'NJF' if opt['--pol'].upper() == 'N' else 'PJF'
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Vgs[{d[:,0].min():g},{d[:,0].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} {typ} (VTO={res['VTO']:.4g} BETA={res['BETA']:.4e} LAMBDA={res['LAMBDA']:.4g})"
        print(card)
    else:
        d = _read_csv(csv_p, 3)
        res = fit_triode(d[:, 0], d[:, 1], d[:, 2])
        print(f"* gmk: UNVERIFIED src={opt['--src']} fit_range=Va[{d[:,1].min():g},{d[:,1].max():g}]V max_err={res['max_rel_pct']:.2f}%")
        card = f".MODEL {opt['--name']} TRIODE (MU={res['MU']:.4g} EX={res['EX']:.4g} KG1={res['KG1']:.4g} KP={res['KP']:.4g} KVB={res['KVB']:.4g})"
        print(card)
    if verify_sp:
        verify_with_ngspice(mode, card, opt['--name'], d, opt['--pol'], float(opt['--t']))


if __name__ == '__main__':
    main()
