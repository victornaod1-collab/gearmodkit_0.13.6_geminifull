import sys, math, importlib.util, numpy as np, json
sys.path.insert(0,'/home/claude/w/kit/tools'); sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('gmk','/home/claude/w/kit/tools/gmk.py'); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
import dk
lev=float(sys.argv[1]); extra=sys.argv[2] if len(sys.argv)>2 else ''
opt={'--board':'MAIN','--set':'SW2a=HI,SW2b=HI,U6=1001,U7=1100,U8=1100','--close':'','--gnd':'0V,GND','--map':'sync_map.tsv','--models':__import__('os').environ.get('MODELS','spice/models.lib'),'--load':'','--in':'IN_HOT,IN_COLD','--out':'OUT_HOT,OUT_COLD','--f':'1000','--rs':'0','--core':'on','--fit':'','--linearize':extra,'--ppc':'auto'}
S=g.dk_setup('netlist/TS500.net',opt)
M=S['model']; m=S['m']; ix=S['ix']; u=m['unit']
fs=48000*8; M.set_fs(float(fs))
n=fs//1  # 1 s
t=np.arange(n)/fs
x_in=math.sqrt(2)*0.7745966692414834*10**(lev/20)*np.sin(2*math.pi*1000*t)
nodes=sys.argv[3].split(',') if len(sys.argv)>3 else ['IN_HOT','DRIVE_OUT','PREEMP_IN','VU1_A','SAT_CLAMP','SAT_OUT','RECORD_IN','HEAD_DRV_U3A','PLAYBACK_OUT','OUT_HOT','OUT_COLD']
probes={}
for nd in nodes:
    try: probes[nd]=u(ix(nd))
    except Exception as e: print('skip',nd,e)
x0,ok=M.dc(); K=M.K
s=K*(m['Q']@x0); v=M.v_dc.copy(); Q2=2*K*m['Q']
Pu,Pdc,PU=M.P; Xu,Xdc,XU,XN=M.Xu,M.Xdc,M.XU,M.XN
Pm=np.array(list(probes.values())); rec=np.zeros((len(probes),n//2)); 
for k_,un in enumerate(x_in):
    p=Pu*un+Pdc+PU@s
    v,it,conv=M.newton(p,v)
    i,_=M.dev.eval(v)
    x=Xu*un+Xdc+XU@s-XN@i
    for dv in M.dev.d:
        if dv['kind']=='CORE' and dv['p'].get('HYST',0.0)>0.0:
            lh=dv['p'].get('L_HIST',0.0); dv['p']['L_HIST']=lh+(1.0-math.exp(-1.0/(M.fs*0.002)))*(float(v[dv['k']])-lh)
    if k_>=n//2: rec[:,k_-n//2]=Pm@x
    s=Q2@x-s
N=n//2; w=np.hanning(N) if False else None
for j,nd in enumerate(probes):
    y=rec[j]; Y=np.fft.rfft(y)/N; fb=lambda h: abs(Y[int(round(h*1000*N/fs))])
    f1=fb(1)
    print(f'{nd:14s} dc {Y[0].real:9.4f} V  H1 {20*math.log10(max(f1,1e-30)*2):7.2f} dBV pk  '+' '.join(f'H{h} {20*math.log10(max(fb(h),1e-30)/f1):7.1f}' for h in range(2,6)))
