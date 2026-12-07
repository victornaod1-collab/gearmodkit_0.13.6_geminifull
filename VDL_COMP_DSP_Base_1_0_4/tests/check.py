"""Native implementation check only. Python stdlib + installed C++ compiler."""
import hashlib,json,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from compiler import compile_cpp

def main():
    result={'status':'NOT RUN','scope':'Native implementation infrastructure; not sound, hardware fidelity or release acceptance.','checks':[],
            'limitations':['JUCE callback, Windows/MSVC and DAW not verified by this check','Locks/I/O not instrumented; no alias test','Silence/reset and exact delayed bypass are base contracts; document justified device-specific changes'],
            'source_sha256':{p.relative_to(ROOT).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted((ROOT/'source').rglob('*')) if p.is_file()}}
    target=ROOT/'CHECK_RESULTS.json'
    target.write_text(json.dumps(result,indent=2)+'\n')
    try:
        extra=[]
        if sys.platform.startswith('linux'):
            extra=['-DVDL_WRAP_C_HEAP=1','-Wl,--wrap=malloc,--wrap=calloc,--wrap=realloc,--wrap=free','-fno-builtin-malloc','-fno-builtin-calloc','-fno-builtin-realloc','-fno-builtin-free']
        result['C_heap_instrumentation']='linker-wrapped' if extra else 'NOT AVAILABLE; C++ new/delete only'
        with tempfile.TemporaryDirectory(dir=ROOT) as td:
            exe=compile_cpp(ROOT/'tests/core_check.cpp',Path(td)/('check.exe' if sys.platform=='win32' else 'check'),[ROOT/'source',ROOT/'tests'],extra=extra)
            for arg,expected in [(a,1) for a in ['new','reset']+(['malloc'] if extra else [])]+[('',0)]:
                r=subprocess.run([str(exe)]+([arg] if arg else []),capture_output=True,text=True)
                name='guard negative control: '+arg if arg else 'core RT/reset/finite/silence/bypass-PDC, five rates'
                ok=r.returncode==expected
                result['checks'].append({'name':name,'status':'PASS' if ok else 'FAIL','returncode':r.returncode,'output':r.stdout+r.stderr})
                print(('PASS ' if ok else 'FAIL ')+name,flush=True)
        with tempfile.TemporaryDirectory(dir=ROOT) as td:
            exe=compile_cpp(ROOT/'tests/runtime_check.cpp',Path(td)/('runtime.exe' if sys.platform=='win32' else 'runtime'),[ROOT/'source'])
            r=subprocess.run([str(exe)],capture_output=True,text=True)
            ok=r.returncode==0
            result['checks'].append({'name':'model/runtime contracts','status':'PASS' if ok else 'FAIL','output':r.stdout+r.stderr})
            print(('PASS ' if ok else 'FAIL ')+'model/runtime contracts',flush=True)
        result['status']='PASS' if all(c['status']=='PASS' for c in result['checks']) else 'FAIL'
    except Exception as e:
        result.update(status='FAIL',error=str(e));print('STOP: '+str(e),file=sys.stderr)
    finally:target.write_text(json.dumps(result,indent=2)+'\n')
    return 0 if result['status']=='PASS' else 1
if __name__=='__main__':sys.exit(main())
