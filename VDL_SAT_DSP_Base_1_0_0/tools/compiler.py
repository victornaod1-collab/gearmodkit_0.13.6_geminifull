"""Portable C/C++ compiler; discover Visual Studio without changing the user's shell."""
from pathlib import Path
import functools, os, shutil, subprocess, tempfile

@functools.lru_cache(maxsize=1)
def toolchain():
    env = dict(os.environ)
    compiler = next((shutil.which(n) for n in [env.get('CXX',''),'cl','clang++','g++','c++'] if n and shutil.which(n)), None)
    if not compiler and os.name == 'nt':
        where = Path(env.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe'
        if where.is_file():
            p = subprocess.run([str(where),'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath'],capture_output=True,text=True,check=True)
            if p.stdout.strip():
                script = Path(p.stdout.strip())/'Common7/Tools/VsDevCmd.bat'
                command = f'call "{script}" -no_logo -arch=x64 -host_arch=x64 >nul && set'
                # cmd.exe does not use the MS CRT argv quoting rules. Pass its fixed command line
                # as a string so the quotes around a Visual Studio path with spaces survive intact.
                cmdline = subprocess.list2cmdline([env.get('COMSPEC','cmd.exe')])+' /d /s /c "'+command+'"'
                p = subprocess.run(cmdline,capture_output=True,text=True,errors='replace',check=True)
                for line in p.stdout.splitlines():
                    if '=' in line and not line.startswith('='):
                        key,value=line.split('=',1)
                        for existing in list(env):
                            if existing.upper()==key.upper():del env[existing]
                        env[key]=value
                compiler=shutil.which('cl',path=next((v for k,v in env.items() if k.upper()=='PATH'),''))
    if not compiler:raise RuntimeError('Missing C++ compiler. Windows: install Visual Studio C++ workload; macOS: Xcode command-line tools; Linux: g++. Capture analysis does not need a compiler.')
    return compiler,env

def compile_cpp(source,out,include,shared=False,extra=()):
    c,env=toolchain();source=Path(source).resolve();out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        if Path(c).stem.lower() in ('cl','clang-cl'):
            lang=['/TC','/std:c17'] if source.suffix.lower()=='.c' else ['/std:c++17','/EHsc']
            cmd=[c,'/nologo','/O2','/DNOMINMAX',*lang,*['/I'+str(Path(p).resolve()) for p in include],str(source),'/Fo:'+str(Path(td)/'unit.obj')]
            cmd+=['/LD','/link','/OUT:'+str(out)] if shared else ['/Fe:'+str(out)]
        else:
            cmd=[c,'-O2',*([] if source.suffix.lower()=='.c' else ['-std=c++17']),*(['-shared','-fPIC'] if shared else []),*['-I'+str(Path(p).resolve()) for p in include],str(source),'-o',str(out)]
        cmd+=list(extra)
        p=subprocess.run(cmd,cwd=td,env=env,capture_output=True,text=True,errors='replace')
        if p.returncode:raise RuntimeError(p.stdout+p.stderr)
    return out
