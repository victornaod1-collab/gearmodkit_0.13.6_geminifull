from pathlib import Path
import hashlib,json,re,subprocess,sys,tempfile
P=Path(__file__).resolve().parents[1];sys.path.insert(0,str(P/'tools'))
from compiler import compile_cpp
checks=[]

def add(ok,name,**extra):
    checks.append(dict(pass_=bool(ok),check=name,**extra));print(('PASS ' if ok else 'FAIL ')+name,flush=True)
def clean(s):
    return re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"',' ',s,flags=re.S)
for p in (P/'source').rglob('*'):
    if p.suffix not in ('.h','.cpp'):continue
    s=p.read_text(encoding='utf-8')
    if p.name=='PluginProcessor.cpp':s=s.split('// RT_BEGIN',1)[1].split('// RT_END',1)[0]
    s=clean(s)
    bad=re.findall(r'\b(?:new|delete|malloc|calloc|realloc|free|aligned_alloc|posix_memalign|_aligned_malloc|_aligned_free|alloca|unique_ptr|shared_ptr|make_unique|make_shared|mutex|recursive_mutex|lock_guard|unique_lock|fopen|fwrite|printf|cout|cerr|sleep|wait)\b|\.(?:resize|reserve|push_back|emplace_back|shrink_to_fit)\s*\(',s)
    if p.name=='PluginProcessor.cpp':bad+=re.findall(r'\.reset\s*\(',s)
    add(not bad,'RT source audit '+p.relative_to(P).as_posix(),found=bad)
with tempfile.TemporaryDirectory() as td:
    td=Path(td);extra=[]
    if sys.platform.startswith('linux'):extra=['-DVDL_WRAP_C_HEAP','-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free','-fno-builtin-malloc','-fno-builtin-calloc','-fno-builtin-realloc','-fno-builtin-free']
    exe=compile_cpp(P/'tests/rt_probe.cpp',td/('rt.exe' if sys.platform=='win32' else 'rt'),[P/'source'],extra=extra)
    for arg in ('new','reset',*(['malloc'] if extra else [])):
        r=subprocess.run([str(exe),arg],capture_output=True,text=True)
        add(r.returncode==1,'RT guard rejects deliberate '+arg,output=r.stdout.strip())
    r=subprocess.run([str(exe)],capture_output=True,text=True)
    add(r.returncode==0,'RT automation/rates/block sizes: zero allocation AND deallocation',output=r.stdout.strip())
    # Bypass must produce the dry sample at reported PDC, independently of fitted sound.
    render=compile_cpp(P/'tests/render_wav.cpp',td/('render.exe' if sys.platform=='win32' else 'render'),[P/'source'])
    import struct
    x=[0.0]*1200;x[0]=1.0
    r=subprocess.run([str(render),'48000','bypass=1'],input=struct.pack('<1200f',*x),capture_output=True)
    y=list(struct.unpack('<1200f',r.stdout)) if len(r.stdout)==4800 else [];target=[0.0]*1200;target[76]=1.0
    add(r.returncode==0 and y==target,'Bypass PDC exactly 76 samples')
result=dict(status='PASS' if all(c['pass_'] for c in checks) else 'FAIL',checks=checks,
    scope='Core and lexical callback audit; not an instrumented JUCE host/DAW execution. Linux C heap wrapping covers this executable, not arbitrary external shared libraries.',
    c_heap_runtime='linker-wrapped malloc/calloc/realloc/free' if sys.platform.startswith('linux') else 'NOT INSTRUMENTED: source audit + C++ new/delete only; native C allocator instrumentation still required',
    source_sha256={p.relative_to(P).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (P/'source').rglob('*') if p.is_file()})
(P/'tests/RESULTS.json').write_text(json.dumps(result,indent=2)+'\n')
raise SystemExit(result['status']!='PASS')
