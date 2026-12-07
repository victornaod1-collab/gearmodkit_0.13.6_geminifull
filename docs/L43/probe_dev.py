import sys, math, os, importlib.util, numpy as np
sys.path.insert(0,'/home/claude/w/kit/tools'); sys.dont_write_bytecode=True
spec=importlib.util.spec_from_file_location('gmk','/home/claude/w/kit/tools/gmk.py'); g=importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
lev=float(sys.argv[1]); mp=os.environ.get('MODELS','spice/models.lib'); netp=os.environ.get('NET','netlist/TS500.net')
opt={'--board':'MAIN','--set':os.environ.get('SETS','SW2a=HI,SW2b=HI,U6=1001,U7=1100,U8=1100'),'--close':'','--gnd':'0V,GND','--map':'sync_map.tsv','--models':mp,'--load':'','--in':'IN_HOT,IN_COLD','--out':'OUT_HOT,OUT_COLD','--f':'1000','--rs':'0','--core':'on','--fit':'','--linearize':'','--ppc':'auto'}
S=g.dk_setup(netp,opt); M=S['model']; m=S['m']; ix=S['ix']; u=m['unit']
fs=48000*8; M.set_fs(float(fs)); n=fs//2
t=np.arange(n)/fs
x_in=math.sqrt(2)*0.7745966692414834*10**(lev/20)*np.sin(2*math.pi*1000*t)
nodes=['SAT_CLAMP','SAT_ZK','SAT_D3_K','OUT_HOT']
P=np.array([u(ix(nd)) for nd in nodes])
dv={d['ref']:d for d in S['devs'] if d['ref'] in ('D1','D2','D3')}
x0,ok=M.dc(); K=M.K; s=K*(m['Q']@x0); v=M.v_dc.copy(); Q2=2*K*m['Q']
Pu,Pdc,PU=M.P; Xu,Xdc,XU,XN=M.Xu,M.Xdc,M.XU,M.XN
N=n//2; recn=np.zeros((len(nodes),N)); reci={r:np.zeros(N) for r in dv}; recv={r:np.zeros(N) for r in dv}
for k_,un in enumerate(x_in):
    p=Pu*un+Pdc+PU@s; v,it,conv=M.newton(p,v); i,_=M.dev.eval(v)
    x=Xu*un+Xdc+XU@s-XN@i
    if k_>=N:
        j=k_-N; recn[:,j]=P@x
        for r,d in dv.items(): reci[r][j]=i[d['k']]; recv[r][j]=v[d['k']]
    s=Q2@x-s
def an(y,name,unit):
    Y=np.fft.rfft(y)/N; f=lambda h:abs(Y[int(round(h*1000*N/fs))])
    print(f'{name:12s} dc {Y[0].real:11.4e} {unit} | H1 {2*f(1):10.4e} H2 {2*f(2):10.4e} ({20*math.log10(max(f(2),1e-30)/max(f(1),1e-30)):6.1f} dBc) | min {y.min():10.3e} max {y.max():10.3e}')
for j,nd in enumerate(nodes): an(recn[j],nd,'V')
for r in dv: an(reci[r],'i('+r+')','A'); an(recv[r],'v('+r+')','V')
