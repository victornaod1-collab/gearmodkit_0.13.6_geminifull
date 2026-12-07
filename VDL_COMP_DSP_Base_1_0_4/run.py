"""COMP runtime + existing prediction tools. No fitting or automatic capture."""
from pathlib import Path
import argparse,json,re,shutil,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parent

def main():
 if len(sys.argv)>1 and sys.argv[1] in ('predict','compare','alias'):
  return subprocess.call([sys.executable,str(ROOT/'tools/diagnostics.py'),*sys.argv[1:]],cwd=ROOT)
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='cmd',required=True)
 q=sub.add_parser('new');q.add_argument('name');q.add_argument('code')
 sub.add_parser('check');q=sub.add_parser('build');q.add_argument('--juce',required=True,type=Path)
 for name in ('predict','compare','alias'):
  q=sub.add_parser(name,add_help=False);q.add_argument('args',nargs=argparse.REMAINDER)
 a=p.parse_args()
 if a.cmd in ('predict','compare','alias'):
  return subprocess.call([sys.executable,str(ROOT/'tools/diagnostics.py'),a.cmd,*a.args],cwd=ROOT)
 if a.cmd=='new':
  if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,47}',a.name) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{3}',a.code) or not any(c.isupper() for c in a.code):raise ValueError('Use a simple name and a unique 4-character code, first a letter, including uppercase (e.g. MyComp Mcp1).')
  dest=ROOT/'projects'/a.name
  if dest.exists():raise ValueError('Project exists; choose another name. Nothing overwritten.')
  dest.parent.mkdir(exist_ok=True)
  # Prepare elsewhere first; only expose a complete project.
  with tempfile.TemporaryDirectory(dir=dest.parent) as td:
   stage=Path(td)/a.name;stage.mkdir()
   for name in ('source','tests','tools'):
    shutil.copytree(ROOT/name,stage/name,ignore=shutil.ignore_patterns('__pycache__'))
   for name in ('run.py','COMP_BASE.bat','CMakeLists.txt','README.md','start_here.md','VERSION','UPSTREAM_SOURCE.json'):
    shutil.copy2(ROOT/name,stage/name)
   f=stage/'CMakeLists.txt';s=f.read_text()
   s=re.sub(r'project\([^ ]+ VERSION',f'project({a.name} VERSION',s)
   s=re.sub(r'set\(VDL_PRODUCT_NAME "[^"]+"',f'set(VDL_PRODUCT_NAME "{a.name}"',s)
   s=re.sub(r'set\(VDL_PLUGIN_CODE "[^"]+"',f'set(VDL_PLUGIN_CODE "{a.code}"',s)
   s=re.sub(r'set\(VDL_BUNDLE_ID "[^"]+"',f'set(VDL_BUNDLE_ID "audio.vdoan.{a.name.lower()}"',s);f.write_text(s)
   shutil.move(str(stage),str(dest))
  print(f'Created {dest}. Diagnostic demo only; read start_here.md.');return 0
 if a.cmd=='check':return subprocess.call([sys.executable,str(ROOT/'tests/check.py')],cwd=ROOT)
 if a.cmd=='build':
  cmake=shutil.which('cmake');ctest=shutil.which('ctest')
  if not cmake or not ctest:raise ValueError('Install CMake with PATH enabled (cmake and ctest required).')
  juce=a.juce.resolve()
  if not (juce/'modules/juce_core').is_dir():raise ValueError('--juce must point to a local JUCE source root.')
  build=ROOT/'build/plugin'
  subprocess.run([cmake,'-S',str(ROOT),'-B',str(build),'-DVDL_BUILD_PLUGIN=ON',f'-DVDL_JUCE_DIR={juce}','-DCMAKE_BUILD_TYPE=Release'],check=True)
  subprocess.run([cmake,'--build',str(build),'--config','Release'],check=True)
  subprocess.run([ctest,'--test-dir',str(build),'-C','Release','--output-on-failure'],check=True)
  print(f'Build/CTest complete: {build}/VDLComp_artefacts. DAW/pluginval NOT RUN.');return 0
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as e:
  print(f'ERROR: {e}',file=sys.stderr);sys.exit(1)
