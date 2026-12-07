"""Standalone SAT runtime workflow. Python standard library only; no fitting."""
from pathlib import Path
import argparse,json,re,shutil,subprocess,sys,xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parent

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('new',help='Copy runnable demo into a separate named project')
    p.add_argument('name');p.add_argument('code',help='Unique 4-character VST3 code, e.g. Sat1')
    p=sub.add_parser('check',help='Run source audit, core RT probe and bypass PDC check');p.add_argument('project',nargs='?',default='.')
    p=sub.add_parser('build',help='Build VST3 using CMake and a local JUCE checkout')
    p.add_argument('project',nargs='?',default='.');p.add_argument('--juce',required=True,type=Path)
    p=sub.add_parser('renderer',help='Compile offline mono float32 stdin/stdout renderer');p.add_argument('project',nargs='?',default='.')
    a=parser.parse_args()
    if a.command=='new':
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,47}',a.name):raise ValueError('Name: start with a letter; use letters/digits/underscore, max 48 characters.')
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{3}',a.code) or not any(c.isupper() for c in a.code):raise ValueError('Code: 4 letters/digits, first a letter, at least one uppercase; choose a unique product code.')
        dst=ROOT/'projects'/a.name
        if dst.exists():raise ValueError(f'Project already exists: {dst}. Choose another name; nothing overwritten.')
        dst.mkdir(parents=True)
        try:
            for name in ('source','tests','tools'):
                shutil.copytree(ROOT/name,dst/name,ignore=shutil.ignore_patterns('__pycache__','RESULTS.json'))
            for name in ('run.py','SAT_BASE.bat','README.md','AGENTS.md','CMakeLists.txt','Project.jucer','VERSION','UPSTREAM_SOURCE.json'):
                shutil.copy2(ROOT/name,dst/name)
            s=(dst/'CMakeLists.txt').read_text()
            s=re.sub(r'project\([^ ]+ VERSION',f'project({a.name} VERSION',s)
            s=re.sub(r'PRODUCT_NAME "[^"]+"',f'PRODUCT_NAME "{a.name}"',s)
            s=re.sub(r'PLUGIN_CODE [A-Za-z0-9]{4}',f'PLUGIN_CODE {a.code}',s)
            s=re.sub(r'BUNDLE_ID "[^"]+"',f'BUNDLE_ID "audio.vdoan.{a.name.lower()}"',s)
            (dst/'CMakeLists.txt').write_text(s)
            p=dst/'Project.jucer';tree=ET.parse(p);r=tree.getroot();r.set('name',a.name);r.set('pluginCode',a.code);r.set('bundleIdentifier','audio.vdoan.'+a.name.lower());r.find('MAINGROUP').set('name',a.name)
            for config in r.findall('.//CONFIGURATION'):config.set('targetName',a.name)
            tree.write(p,encoding='utf-8',xml_declaration=True)
        except Exception:
            shutil.rmtree(dst);raise
        print(f'Created {dst}\nDiagnostic demo only. Read AGENTS.md; implement the device sound before delivery.')
        return
    project=Path(a.project).resolve()
    if not (project/'source/DspCore.h').is_file():raise ValueError(f'Not a SAT Base project: {project}')
    if a.command=='check':
        subprocess.run([sys.executable,str(project/'tests/check.py')],cwd=project,check=True)
    elif a.command=='renderer':
        sys.path.insert(0,str(project/'tools'));from compiler import compile_cpp
        exe=project/'build'/('render.exe' if sys.platform=='win32' else 'render')
        compile_cpp(project/'tests/render_wav.cpp',exe,[project/'source']);print(exe)
    elif a.command=='build':
        cmake=shutil.which('cmake')
        if not cmake:raise ValueError('Missing CMake. Install CMake and enable its PATH option.')
        juce=a.juce.resolve()
        if not (juce/'CMakeLists.txt').is_file() or not (juce/'modules/juce_core').is_dir():raise ValueError('--juce must point to the JUCE checkout root containing CMakeLists.txt and modules/.')
        subprocess.run([cmake,'-S',str(project),'-B',str(project/'build/plugin'),f'-DVDL_JUCE_DIR={juce}','-DCMAKE_BUILD_TYPE=Release'],check=True)
        subprocess.run([cmake,'--build',str(project/'build/plugin'),'--config','Release'],check=True)
        subprocess.run(['ctest' if not Path(cmake).with_name('ctest').is_file() else str(Path(cmake).with_name('ctest')),'--test-dir',str(project/'build/plugin'),'-C','Release','--output-on-failure'],check=True)
        print(f'Build + CTest completed. VST3: {project}/build/plugin/VDLRaw_artefacts/Release/VST3 (multi-config), or VDLRaw_artefacts/VST3 (single-config). DAW/pluginval NOT RUN.')

if __name__=='__main__':
    try:main()
    except (ValueError,RuntimeError,OSError,subprocess.CalledProcessError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr);raise SystemExit(1)
