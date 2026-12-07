"""Prediction/diagnostics only. No optimizer, model search or reference-audio input."""
import subprocess
import ctypes as ct
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
try:
 import numpy as np
except ImportError:
 np=None

ROOT=Path(__file__).resolve().parents[1]
DEFINITION='C3-v1:static-valid-H1gain;burst-prebaseline-t50;R64-late4s-AM;R70-finite-tail-t50;R82-raw-harmonics'

def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1<<20),b''):h.update(b)
 return h.hexdigest()

def dump(p,j):Path(p).write_text(json.dumps(j,indent=2,allow_nan=False)+'\n',encoding='utf-8')

class Probe:
 def __init__(self,project,settings=None):
  if np is None:raise RuntimeError('Missing numpy. Run: python -m pip install numpy')
  self.project=Path(project).resolve();settings={} if settings is None else settings
  if not isinstance(settings,dict):raise ValueError('Params must be a JSON object keyed by control ID')
  module_spec=importlib.util.spec_from_file_location('probe_compiler',self.project/'tools/compiler.py')
  mod=importlib.util.module_from_spec(module_spec);module_spec.loader.exec_module(mod)
  self.tmp=tempfile.TemporaryDirectory();self.handles=set()
  try:
   lib=Path(self.tmp.name)/('probe.dll' if sys.platform=='win32' else 'probe.so')
   mod.compile_cpp(ROOT/'tools/block_probe.cpp',lib,[self.project/'source'],shared=True)
   self.lib=ct.CDLL(str(lib));fp=ct.POINTER(ct.c_float)
   self.binary_sha256=sha(lib)
   self.lib.probeCreate.argtypes=[ct.c_double,ct.c_int];self.lib.probeCreate.restype=ct.c_void_p
   self.lib.probeLatency.argtypes=[ct.c_void_p];self.lib.probeLatency.restype=ct.c_int
   self.lib.probeProcess.argtypes=[ct.c_void_p,fp,fp,ct.c_int,ct.c_int,fp,ct.c_int];self.lib.probeProcess.restype=ct.c_int
   self.lib.probeFree.argtypes=[ct.c_void_p];self.lib.probeFree.restype=None
   self.lib.probeParamCount.restype=ct.c_int
   count=self.lib.probeParamCount()
   if not 1<=count<=64:raise ValueError('Need 1..64 Params.h controls')
   for name,restype in [('Id',ct.c_char_p),('Min',ct.c_float),('Max',ct.c_float),('Default',ct.c_float)]:
    f=getattr(self.lib,'probeParam'+name);f.argtypes=[ct.c_int];f.restype=restype
   params=[{'id':self.lib.probeParamId(i).decode('utf-8'),'min':self.lib.probeParamMin(i),'max':self.lib.probeParamMax(i),'default':self.lib.probeParamDefault(i)} for i in range(count)]
   if len({p['id'] for p in params})!=count:raise ValueError('Duplicate control IDs')
   if set(settings)-{p['id'] for p in params}:raise ValueError('Unknown control IDs')
   self.settings={p['id']:settings.get(p['id'],p['default']) for p in params}
   for p in params:
    v=self.settings[p['id']]
    if not all(math.isfinite(p[k]) for k in ['min','max','default']) or not p['min']<=p['default']<=p['max'] or p['min']>=p['max']:raise ValueError('Invalid Params.h range/default')
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not p['min']<=float(np.float32(v))<=p['max']:raise ValueError('Invalid control '+p['id'])
   self.params=np.array(list(self.settings.values()),dtype=np.float32)
  except Exception:self.close();raise
 def create(self,sr):
  h=self.lib.probeCreate(sr,4096)
  if not h:raise RuntimeError('Block prepare failed')
  self.handles.add(h);return h
 def free(self,h):self.lib.probeFree(h);self.handles.remove(h)
 def process(self,h,x,bypass=False):
  x=np.asarray(x,dtype=np.float32)
  if x.ndim!=2 or not 1<=x.shape[1]<=2:raise ValueError('Mono/stereo frames required')
  y=np.empty_like(x);fp=ct.POINTER(ct.c_float)
  for a in range(0,len(x),4096):
   b=min(a+4096,len(x));l=np.array(x[a:b,0],copy=True,order="C");r=np.array(x[a:b,-1],copy=True,order="C")
   rc=self.lib.probeProcess(h,l.ctypes.data_as(fp),r.ctypes.data_as(fp),x.shape[1],b-a,self.params.ctypes.data_as(fp),int(bypass))
   if rc:raise RuntimeError('Block process rejected buffer')
   y[a:b,0]=l
   if x.shape[1]==2:y[a:b,1]=r
  if not np.isfinite(y).all():raise ValueError('Nonfinite block output')
  return y
 def provenance(self):return {'project':self.project.name,'settings':self.settings,'source_sha256':{p.relative_to(self.project).as_posix():sha(p) for p in (self.project/'source').rglob('*') if p.is_file()},'compiled_probe_sha256':self.binary_sha256,'probe_sha256':sha(ROOT/'tools/block_probe.cpp'),'compiler_module_sha256':sha(self.project/'tools/compiler.py'),'diagnostics_sha256':sha(ROOT/'tools/diagnostics.py')}
 def close(self):
  for h in list(self.handles):self.free(h)
  if sys.platform=='win32' and getattr(self,'lib',None) is not None:
   import _ctypes
   _ctypes.FreeLibrary(self.lib._handle);self.lib=None
  self.tmp.cleanup()

def scalar_set(j):
 out={'schema':'vdl.comp.scalars.1','definition':DEFINITION,'stimulus_sha256':j['stimulus_sha256'],'source_type':j.get('source_type','unknown'),'session':j.get('session',{}),'map_sha256':j.get('map_sha256'),'qc':j['qc']['status'],'metrics':{}}
 def put(k,v,u,valid=True,reason=''):
  out['metrics'][k]={'value':v,'unit':u,'valid':bool(valid and v is not None),'reason':reason,'rounding_bound':0.}
 for name,rr in j['static'].items():
  for r in rr:put(f'static/{name}/{r["level_dbfs"]:g}/gain',r['gain_db'],'dB',r['valid'],'original static_row validation')
 for name,r in j['program'].items():put(f'program/{name}/t50',r['t50_ms'],'ms',r['status']=='finite_window_observation',r['status'])
 for name,c in j['ladder'].items():
  for event,r in c['events'].items():put(f'ladder/{name}/{event}/t50',r.get('t50_ms'),'ms',r['status']=='finite_window_observation',r['status'])
 for name,c in j['am'].items():
  for f,r in c['windows']['late4s']['frequencies'].items():
   valid=r['signal_qualified'] and c['stationarity'][f]['stationary_qualified']
   for field,unit in [('transfer_magnitude','dB/dB'),('transfer_phase_deg','deg')]:put(f'am/{name}/{float(f):g}/{field}',r[field],unit,valid,'R64 signal/stationarity screens')
 for name,rr in j['harmonics'].items():
  for r in rr:
   prefix=f'harmonics/{name}/{r["level_dbfs"]:g}'
   put(prefix+'/gain',r['gain_db'],'dB',False,'raw unqualified finite history')
   for k in [2,3,5]:
    for field,unit in [('db','dBr'),('ph','deg')]:put(prefix+f'/H{k}/{field}',r.get(f'H{k}',{}).get(field),unit,False,'R82 raw unqualified; no noise/phase qualification')
 return out

def report_text(s):
 lines=['VDL_DSP_SCALARS_V1','SOURCE_TYPE '+s['source_type'],'No hardware fidelity claim; no fit or optimization.','metric | value | unit | valid']
 lines += [f'{k} | {v["value"]} | {v["unit"]} | {v["valid"]}' for k,v in s['metrics'].items()]
 # Exact machine block makes text transfer lossless; human table is for reading only.
 return '\n'.join(lines)+'\nBEGIN_COMP_SCALARS_JSON\n'+json.dumps(s,separators=(',',':'),allow_nan=False)+'\nEND_COMP_SCALARS_JSON\n'

def load_scalars(path):
 text=Path(path).read_text(encoding='utf-8')
 if 'BEGIN_COMP_SCALARS_JSON\n' in text:
  j=json.loads(text.split('BEGIN_COMP_SCALARS_JSON\n',1)[1].split('\nEND_COMP_SCALARS_JSON',1)[0])
 else:
  try:j=json.loads(text)
  except json.JSONDecodeError:return legacy_text(text)
 return load_scalars_object(j)

def load_scalars_object(j):
 if j.get('schema')=='vdl.comp.c3.1':j=scalar_set(j)
 if j.get('schema') not in ['vdl.comp.scalars.1','vdl.dsp.scalars.1']:raise ValueError('Unsupported report/params schema; existing data stays NOT AVAILABLE. No extra capture required.')
 if not all(k in j for k in ['definition','stimulus_sha256','source_type','qc','metrics']) or not isinstance(j['metrics'],dict):raise ValueError('Incomplete scalar contract')
 for k,m in j['metrics'].items():
  if not isinstance(m,dict) or not isinstance(m.get('valid'),bool) or m.get('unit') not in ['dB','ms','deg','dBr','dB/dB']:raise ValueError('Invalid scalar metadata '+k)
  v=m.get('value')
  if v is not None and (isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v)):raise ValueError('Nonfinite/invalid scalar '+k)
  bound=m.get('rounding_bound',0)
  if isinstance(bound,bool) or not isinstance(bound,(int,float)) or not math.isfinite(bound) or bound<0:raise ValueError('Invalid rounding bound '+k)
 return j

def legacy_text(text):
 # Compatibility with the already-shipped compact reader. Do not invent omitted scalars/quality flags.
 h=re.search(r'^STIMULUS_SHA256 (\w+)$',text,re.M)
 if not text.startswith('C3 ADD-ON 0.1.0') or not h:raise ValueError('Unsupported text report. No data-request loop; use existing supported report/params if available.')
 s={'schema':'vdl.comp.scalars.1','definition':DEFINITION,'stimulus_sha256':h[1],'source_type':'unknown','session':{},'qc':'PASS' if 'CAPTURE_QC PASS ' in text else 'NOT AVAILABLE','metrics':{},'legacy_rounded_text':True}
 src=re.search(r'^SOURCE: (\w+) \| (.*)$',text,re.M)
 if src:
  s['source_type']=src[1]
  try:s['session']=json.loads(src[2])
  except json.JSONDecodeError:pass
 def put(k,token,unit,valid):
  if token=='-':v=None;bound=0
  else:
   v=float(token)
   if not math.isfinite(v):raise ValueError('Nonfinite legacy number')
   mant,_,ex=token.lower().partition('e');dec=len(mant.split('.')[1]) if '.' in mant else 0
   bound=.5*10**((int(ex) if ex else 0)-dec)
  s['metrics'][k]={'value':v,'unit':unit,'valid':bool(valid and v is not None),'rounding_bound':bound,'reason':'legacy rounded text; omitted metrics unavailable'}
 section=None
 for line in text.splitlines():
  if line.startswith('COMP_STATIC_'):section=line.split(':')[0]
  m=re.match(r'  L=(\S+) gain=(\S+)dB valid=(True|False)',line)
  if m and section:put(f'static/{section}/{float(m[1]):g}/gain',m[2],'dB',m[3]=='True')
  m=re.match(r'(PROGRAM_\S+): (\S+) (\w+) baseline_range=',line)
  if m:put(f'program/{m[1]}/t50',m[2],'ms',m[3]=='finite_window_observation')
  m=re.match(r'(C3_AM_\S+): mag=\[(.*?)\] ph=\[(.*?)\] Q=\[(.*?)\]',line)
  if m:
   mags=m[2].split(',');phs=m[3].split(',');qq=m[4].split(',')
   if not len(mags)==len(phs)==len(qq)==6:raise ValueError('Malformed AM text')
   for f,a,b,q in zip([.5,2,8,32,128,512],mags,phs,qq):
    put(f'am/{m[1]}/{f:g}/transfer_magnitude',a,'dB/dB',q=='1');put(f'am/{m[1]}/{f:g}/transfer_phase_deg',b,'deg',q=='1')
  m=re.match(r'(C3_LADDER_\S+): \[(.*?)\] (.*?) \|',line)
  if m:
   vv=m[2].split(',');states=m[3].split('/')
   if len(vv)!=4 or len(states)!=4:raise ValueError('Malformed ladder text')
   for e,v,st in zip(['up','back_from_up','down','back_from_down'],vv,states):put(f'ladder/{m[1]}/{e}/t50',v,'ms',st=='finite_window_observation')
 if not s['metrics']:raise ValueError('No supported scalars in existing text')
 return s

def compare(pred,reference,out,policy=None):
 pred_path=Path(pred);ref_path=Path(reference)
 pred=load_scalars(pred);ref=load_scalars(reference)
 if pred.get('map_sha256') and ref.get('map_sha256') and pred['map_sha256']!=ref['map_sha256']:raise ValueError('Incompatible measurement map')
 if pred['definition']!=ref['definition'] or pred.get('stimulus_sha256')!=ref.get('stimulus_sha256'):raise ValueError('Incompatible measurement definition or stimulus; no comparison performed.')
 cfg=json.loads(Path(policy).read_text()) if policy else {}
 if not isinstance(cfg,dict) or not isinstance(cfg.get('metrics',{}),dict):raise ValueError('Policy must contain a metrics mapping')
 approval=cfg.get('approval',{});approved=approval.get('status')=='user_approved' and bool(approval.get('reference'))
 limits=cfg.get('metrics',{})
 for k,g in limits.items():
  if not isinstance(g,dict) or isinstance(g.get('abs_tolerance'),bool) or not isinstance(g.get('abs_tolerance'),(int,float)) or not math.isfinite(g['abs_tolerance']) or g['abs_tolerance']<0 or g.get('unit') not in ['dB','ms','deg','dBr','dB/dB']:raise ValueError('Invalid tolerance/unit for '+k)
 # Require an explicit list of intended comparisons; never compute overall PASS on a convenient intersection.
 keys=sorted(limits) if limits else sorted(set(pred['metrics'])|set(ref['metrics']))
 rows=[]
 for k in keys:
  a=pred['metrics'].get(k);b=ref['metrics'].get(k);gate=limits.get(k);row={'metric':k,'prediction':None if not a else a.get('value'),'measurement':None if not b else b.get('value'),'status':'NOT RUN','delta':None}
  if not a or not b:row['reason']='NOT AVAILABLE in one report'
  elif a['unit']!=b['unit']:row['reason']='unit mismatch'
  elif a.get('value') is None or b.get('value') is None:row['reason']='scalar not identified'
  else:
   delta=a['value']-b['value'];delta=(delta+180)%360-180 if a['unit']=='deg' else delta
   row.update(delta=delta,unit=a['unit'])
   if pred.get('qc')!='PASS' or ref.get('qc')!='PASS':row['reason']='QC not PASS'
   elif not a.get('valid') or not b.get('valid'):row['reason']='unqualified/resolution-limited/raw observation'
   elif not approved or not gate:row['reason']='No user-approved tolerance'
   else:
    tol=gate.get('abs_tolerance');unit=gate.get('unit')
    if isinstance(tol,bool) or not isinstance(tol,(int,float)) or not math.isfinite(tol) or tol<0 or unit!=a['unit']:raise ValueError('Invalid tolerance/unit for '+k)
    bound=a.get('rounding_bound',0)+b.get('rounding_bound',0)
    if abs(delta)+bound<=tol:row['status']='PASS'
    elif abs(delta)-bound>tol:row['status']='FAIL'
    else:row['reason']='rounded-text uncertainty overlaps threshold'
  rows.append(row)
 status='FAIL' if any(r['status']=='FAIL' for r in rows) else 'PASS' if rows and all(r['status']=='PASS' for r in rows) else 'NOT RUN'
 result={'schema':'vdl.comp.compare.1','status':status,'inputs_sha256':{'prediction':sha(pred_path),'reference':sha(ref_path)},'approval':approval,'scope':'Only explicitly configured valid scalars; not hardware fidelity or release acceptance. No gain/latency/model fitting.','prediction_source_type':pred['source_type'],'reference_source_type':ref['source_type'],'prediction_session':pred.get('session',{}),'reference_session':ref.get('session',{}),'execution_status':'COMPLETED','settings_equivalence':'Operator review required; settings are not automatically equated across devices.','rows':rows}
 folder=Path(out)
 if folder.exists():raise ValueError('Existing output preserved: '+str(folder))
 folder.mkdir(parents=True);dump(folder/'COMPARE.json',result)
 (folder/'COMPARE_REPORT.txt').write_text('COMPARE '+status+'\n'+result['scope']+'\n'+'\n'.join(f'{r["metric"]} | {r["prediction"]} | {r["measurement"]} | delta={r["delta"]} | {r["status"]} | {r.get("reason", "")}' for r in rows)+'\n',encoding='utf-8')
 print('COMPARE '+status,flush=True);return result

def predict_c3(project,stim,out,settings=None,reader=None):
 if reader is None:raise ValueError('Specify --reader PATH_TO_C3_ADDON; stimulus/reader remain separate.')
 reader=Path(reader).resolve()
 contract=json.loads((ROOT/'tools/READER_CONTRACT.json').read_text())
 for name,digest in contract['files'].items():
  if not (reader/name).is_file() or sha(reader/name)!=digest:raise ValueError('Reader version mismatch: '+name+'; prediction not run. Existing reader preserved.')
 import soundfile as sf
 sys.path.insert(0,str(reader))
 from generator import verify,WAV
 from analysis import analyze
 m,rows=verify(stim);folder=Path(out)
 if folder.exists():raise ValueError('Existing prediction preserved')
 folder.mkdir(parents=True);probe=None
 try:
  probe=Probe(project,settings);info=sf.info(Path(stim)/m.get('wav',WAV))
  with tempfile.TemporaryDirectory() as td:
   audio=Path(td)/'prediction.wav';h=probe.create(info.samplerate);lat=probe.lib.probeLatency(h)
   if not 0<=lat<=info.samplerate:raise ValueError('Unsupported latency')
   with sf.SoundFile(Path(stim)/m.get('wav',WAV)) as src,sf.SoundFile(audio,'w',samplerate=info.samplerate,channels=info.channels,subtype='FLOAT') as dst:
    for block in src.blocks(blocksize=4096,dtype='float32',always_2d=True):dst.write(probe.process(h,block))
    # Preserve normal signal history and latency; no per-section reset or amplitude normalization.
    tail=lat+2*info.samplerate
    for a in range(0,tail,4096):dst.write(probe.process(h,np.zeros((min(4096,tail-a),info.channels),np.float32)))
   probe.free(h)
   session={'source_type':'synthetic','device':'Candidate C++ block prediction','settings':probe.settings,'provenance':probe.provenance()}
   j=analyze(stim,audio,folder/'candidate',session=session,verified=(m,rows))
  scalars=scalar_set(j);scalars['provenance']=probe.provenance();scalars['latency_samples']=lat;scalars['reader_contract']=contract
  dump(folder/'PREDICTION.json',scalars);(folder/'PREDICTION_REPORT.txt').write_text(report_text(scalars),encoding='utf-8')
  dump(folder/'STATUS.json',{'status':'COMPLETED','hardware_matching':'NOT RUN','model_search':False});print('Prediction completed',flush=True)
 except Exception as e:dump(folder/'STATUS.json',{'status':'FAIL','reason':str(e)});raise
 finally:
  if probe:probe.close()

def spur(y,rate,hz):
 # Same coherent last-second stationary screen as EXP2, without adopting its product-specific -60dBc gate.
 s=np.abs(np.fft.rfft(np.asarray(y[-rate:],dtype=float)))*(2/rate);fund=float(s[hz])
 if not math.isfinite(fund) or fund<=1e-20:raise ValueError('Fundamental absent; alias diagnostic unidentified')
 s[:20]=0;s[hz::hz]=0;s[20001:]=0;k=int(np.argmax(s))
 return float(20*np.log10(max(float(s[k])/fund,1e-300))),k

def alias(project,out,settings=None,smoke=False,policy=None,levels=None):
 folder=Path(out)
 if folder.exists():raise ValueError('Existing alias output preserved')
 folder.mkdir(parents=True);probe=None
 try:
  levels=[-18.,-9.,-3.1] if levels is None else levels
  if not levels or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or v> -3.01029995664 or v< -120 for v in levels):raise ValueError('RMS levels must be finite, -120..-3.0103 dBFS (peak <= 1).')
  probe=Probe(project,settings);rows=[]
  cases=[(48000,17011)] if smoke else [(sr,f) for sr in [44100,48000,88200,96000,192000] for f in [1237,5039,7501,9999,12011,15013,17011,19997]]
  for sr,hz,level in [(sr,f,v) for sr,f in cases for v in levels]:
   x=(np.sqrt(2)*10**(level/20)*np.sin(2*np.pi*hz*np.arange(3*sr)/sr)).astype(np.float32)[:,None]
   h=probe.create(sr)
   try:y=probe.process(h,x)[:,0]
   finally:probe.free(h)
   dbc,f=spur(y,sr,hz);rows.append({'sample_rate':sr,'frequency_hz':hz,'level_dbfs_rms':level,'max_nonharmonic_spur_dbc':dbc,'spur_hz':f})
  cfg=json.loads(Path(policy).read_text()) if policy else {};a=cfg.get('approval',{});gate=cfg.get('max_nonharmonic_spur_dbc');approved=a.get('status')=='user_approved' and bool(a.get('reference'))
  if gate is not None and (isinstance(gate,bool) or not isinstance(gate,(int,float)) or not math.isfinite(gate)):raise ValueError('Invalid alias tolerance')
  for r in rows:r['status']='NOT RUN' if not approved or gate is None else 'PASS' if r['max_nonharmonic_spur_dbc']<=gate else 'FAIL'
  status='NOT RUN' if not approved or gate is None else 'FAIL' if any(r['status']=='FAIL' for r in rows) else 'PASS'
  result={'schema':'vdl.comp.alias.1','status':status,'profile':'smoke' if smoke else 'stationary_40_tones_x_levels','execution_status':'COMPLETED','levels_dbfs_rms':levels,'coverage':'Only current explicit control settings; mono; last second of a 3s coherent sine.','scope':'Inherited stationary NONHARMONIC SPUR screen, not an alias-only decomposition. Gain modulation/noise/drift can contribute; folded components coincident with harmonic bins are excluded. No transient or stereo alias validation.','approval':a,'limit_dbc':gate,'provenance':probe.provenance(),'worst':max(rows,key=lambda x:x['max_nonharmonic_spur_dbc']),'rows':rows}
  dump(folder/'ALIAS.json',result);(folder/'ALIAS_REPORT.txt').write_text(json.dumps(result,indent=2)+'\n');print('ALIAS DIAGNOSTIC COMPLETED; gate '+status,flush=True);return result
 except Exception as e:dump(folder/'STATUS.json',{'status':'FAIL','reason':str(e)});raise
 finally:
  if probe:probe.close()

def predict_tones(project,out,settings=None,plan=None):
 """Synthetic forward prediction only; no reference audio and no parameter search."""
 cfg=json.loads(Path(plan).read_text()) if plan else {'sample_rate':48000,'duration_s':3,'frequencies_hz':[1000,7300],'levels_dbfs_peak':[-18,-6]}
 sr=cfg.get('sample_rate');dur=cfg.get('duration_s');freqs=cfg.get('frequencies_hz');levels=cfg.get('levels_dbfs_peak')
 if isinstance(sr,bool) or not isinstance(sr,int) or not 8000<=sr<=384000:raise ValueError('sample_rate: integer 8000..384000')
 if isinstance(dur,bool) or not isinstance(dur,(int,float)) or not math.isfinite(dur) or not 2<=dur<=60:raise ValueError('duration_s: finite 2..60; final second measured')
 if not isinstance(freqs,list) or not 1<=len(freqs)<=32 or any(isinstance(f,bool) or not isinstance(f,int) or not 20<=f<sr/2 for f in freqs) or len(set(freqs))!=len(freqs):raise ValueError('frequencies_hz: distinct coherent integer Hz, 20..Nyquist')
 if not isinstance(levels,list) or not 1<=len(levels)<=16 or any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not -120<=v<=0 for v in levels) or len(set(levels))!=len(levels):raise ValueError('levels_dbfs_peak: distinct finite values -120..0')
 cfg={'sample_rate':sr,'duration_s':dur,'frequencies_hz':freqs,'levels_dbfs_peak':levels}
 signature=hashlib.sha256(json.dumps(cfg,sort_keys=True,separators=(',',':')).encode()).hexdigest()
 folder=Path(out)
 if folder.exists():raise ValueError('Existing prediction preserved')
 folder.mkdir(parents=True);probe=None
 try:
  probe=Probe(project,settings)
  result={'schema':'vdl.dsp.scalars.1','definition':'tones-v1:reset-each-case;host-rate;last-1s-rectangular-DFT;no-alignment;Hn-dBr','stimulus_sha256':signature,'source_type':'synthetic','qc':'PASS','session':{'settings':probe.settings},'plan':cfg,'metrics':{},'provenance':probe.provenance(),'scope':'Finite-window mono forward observation. No settled-state guarantee, transient/stereo coverage or hardware fidelity claim. Phases include block latency.'}
  def metric(key,v,unit):result['metrics'][key]={'value':v,'unit':unit,'valid':v is not None,'rounding_bound':0.,'reason':'finite-window observation; no hardware qualification'}
  for f in freqs:
   for level in levels:
    amp=10**(level/20);x=(amp*np.sin(2*np.pi*f*np.arange(round(sr*dur))/sr)).astype(np.float32)[:,None]
    h=probe.create(sr)
    try:y=probe.process(h,x)[:,0]
    finally:probe.free(h)
    # Input/output use the same final window, so reported H1 phase includes actual latency.
    X=np.fft.rfft(x[-sr:,0].astype(float));Y=np.fft.rfft(y[-sr:].astype(float));fund=abs(Y[f]);prefix=f'tone/{sr}/{f}/{level:g}'
    identifiable=bool(fund>1e-20)
    metric(prefix+'/H1_gain',float(20*np.log10(fund/abs(X[f]))) if identifiable else None,'dB')
    metric(prefix+'/H1_phase',float(np.angle(Y[f]/X[f],deg=True)) if identifiable else None,'deg')
    for n in [2,3,5]:
     metric(prefix+f'/H{n}',float(20*np.log10(max(abs(Y[n*f])/fund,1e-300))) if identifiable and n*f<sr/2 else None,'dBr')
  dump(folder/'PREDICTION.json',result);(folder/'PREDICTION_REPORT.txt').write_text(report_text(result),encoding='utf-8')
  dump(folder/'STATUS.json',{'status':'COMPLETED','hardware_matching':'NOT RUN','model_search':False});print('PREDICT COMPLETED',flush=True)
  return result
 except Exception as e:dump(folder/'STATUS.json',{'status':'FAIL','reason':str(e)});raise
 finally:
  if probe:probe.close()

def main():
 import argparse
 p=argparse.ArgumentParser(description='Candidate-only forward prediction, REPORT comparison and nonharmonic spur diagnostics. No fit or reference render.')
 sub=p.add_subparsers(dest='command',required=True)
 for cmd in ['predict','alias']:
  a=sub.add_parser(cmd);a.add_argument('--out',type=Path,required=True);a.add_argument('--params',type=Path)
  if cmd=='predict':
   a.add_argument('--plan',type=Path);a.add_argument('--protocol',choices=['tones','c3'],default='tones');a.add_argument('--reader',type=Path);a.add_argument('--stim',type=Path)
  else:a.add_argument('--smoke',action='store_true');a.add_argument('--levels',nargs='+',type=float);a.add_argument('--policy',type=Path)
 a=sub.add_parser('compare');a.add_argument('prediction',type=Path);a.add_argument('reference',type=Path);a.add_argument('--out',type=Path,required=True);a.add_argument('--policy',type=Path)
 args=p.parse_args()
 if args.command=='compare':result=compare(args.prediction,args.reference,args.out,args.policy)
 else:
  settings=json.loads(args.params.read_text()) if args.params else None
  if args.command=='alias':result=alias(ROOT,args.out,settings,args.smoke,args.policy,args.levels)
  elif args.protocol=='c3':
   if not args.reader or not args.stim or args.plan:raise ValueError('C3 needs --reader and --stim; --plan is for tones only')
   result=predict_c3(ROOT,args.stim,args.out,settings,args.reader)
  else:
   if args.reader or args.stim:raise ValueError('Use --protocol c3 with --reader/--stim')
   result=predict_tones(ROOT,args.out,settings,args.plan)
 return 1 if result and result.get('status')=='FAIL' else 0
if __name__=='__main__':
 try:sys.exit(main())
 except (ValueError,RuntimeError,OSError,KeyError,TypeError,ImportError,subprocess.CalledProcessError) as e:print('STOP: '+str(e),file=sys.stderr);sys.exit(2)
