"""Synthetic tooling regression tests; numerical assertions here are not hardware fidelity gates."""
from pathlib import Path
import contextlib,io,json,math,shutil,sys,tempfile
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
import diagnostics as d

def main():
 checks=[]
 def ok(name,condition):
  if not condition:raise AssertionError(name)
  checks.append(name);print('PASS '+name,flush=True)
 def reject(name,f):
  try:f()
  except (ValueError,RuntimeError):ok(name,True);return
  raise AssertionError('Did not reject: '+name)
 with tempfile.TemporaryDirectory() as td:
  td=Path(td);project=td/'fixture';shutil.copytree(ROOT,project,ignore=shutil.ignore_patterns('__pycache__','CHECK_RESULTS.json'))
  def block(expr):
   (project/'source/Block.h').write_text('''#pragma once
namespace vdl_comp { struct Block {
void prepare(double,int){} void reset(){} int latencySamples()const{return 0;}
void process(float* const* ch,int nc,int n,const float*,bool bypass,const float* const* sc=nullptr,int=0) noexcept {
if(!bypass)for(int c=0;c<nc;++c)for(int i=0;i<n;++i){float x=ch[c][i];ch[c][i]='''+expr+''';}
}};}
''')
  block('.5f*x')
  pred=d.predict_tones(project,td/'gain')
  key='tone/48000/1000/-18/H1_gain'
  ok('C++ half-gain known analytic result',abs(pred['metrics'][key]['value']-20*math.log10(.5))<1e-5)
  reject('reject output overwrite',lambda:d.predict_tones(project,td/'gain'))
  reject('reject unknown controls',lambda:d.Probe(project,{'bogus':1}))
  bad=td/'badplan.json';d.dump(bad,{'sample_rate':48000,'duration_s':3,'frequencies_hz':[24000],'levels_dbfs_peak':[-6]})
  reject('reject Nyquist probe',lambda:d.predict_tones(project,td/'bad',plan=bad))
  # Scalar tests use exact machine contract with synthetic provenance only.
  fixture={'schema':'vdl.dsp.scalars.1','definition':'test','stimulus_sha256':'test','source_type':'synthetic','qc':'PASS','metrics':{'gain':{'value':0.,'unit':'dB','valid':True}}}
  a=td/'a.json';b=td/'b.json';policy=td/'policy.json'
  d.dump(a,fixture);d.dump(b,fixture)
  ok('no approved gate gives NOT RUN',d.compare(a,b,td/'diag')['status']=='NOT RUN')
  d.dump(policy,{'approval':{'status':'user_approved','reference':'SYNTHETIC TEST FIXTURE ONLY; not product approval'},'metrics':{'gain':{'unit':'dB','abs_tolerance':.01}}})
  ok('explicit test-fixture gate can PASS',d.compare(a,b,td/'pass',policy)['status']=='PASS')
  fixture['metrics']['gain']['value']=1;d.dump(b,fixture)
  ok('known scalar mismatch FAIL',d.compare(a,b,td/'fail',policy)['status']=='FAIL')
  fixture['metrics']['gain']['valid']=False;d.dump(b,fixture)
  ok('unqualified data never PASS',d.compare(a,b,td/'invalid',policy)['status']=='NOT RUN')
  fixture['metrics']={};d.dump(b,fixture)
  ok('missing metric never PASS',d.compare(a,b,td/'missing',policy)['status']=='NOT RUN')
  fixture['definition']='other';d.dump(b,fixture)
  reject('reject incompatible definition',lambda:d.compare(a,b,td/'def'))
  fixture['definition']='test';fixture['metrics']={'gain':{'value':float('inf'),'unit':'dB','valid':True}}
  b.write_text(json.dumps(fixture));reject('reject nonfinite reference scalar',lambda:d.compare(a,b,td/'nan'))
  fixture['metrics']={'gain':{'value':0.,'unit':'dB','valid':True,'rounding_bound':.02}};d.dump(b,fixture)
  ok('rounded uncertainty cannot create PASS',d.compare(a,b,td/'round',policy)['status']=='NOT RUN')
  fixture['metrics']={'gain':{'value':-179.,'unit':'deg','valid':True}};d.dump(b,fixture)
  fixture['metrics']['gain']['value']=179.;d.dump(a,fixture)
  ok('phase uses circular difference',d.compare(a,b,td/'phase')['rows'][0]['delta']==-2)
  clean=d.alias(project,td/'clean',smoke=True,levels=[-18])
  block('x+.5f*x*x')
  nonlinear=d.alias(project,td/'nonlinear',smoke=True,levels=[-18])
  ok('quadratic folded harmonic found at expected bin',nonlinear['worst']['spur_hz']==13978)
  ok('alias screen distinguishes quadratic from clean gain',nonlinear['worst']['max_nonharmonic_spur_dbc']-clean['worst']['max_nonharmonic_spur_dbc']>60)
  ok('alias without approval stays diagnostic',nonlinear['status']=='NOT RUN' and nonlinear['execution_status']=='COMPLETED')
  nonlinear_pred=d.predict_tones(project,td/'quad')
  expected=20*math.log10(.5*10**(-6/20)/2)
  ok('quadratic H2 matches analytic finite-tone prediction',abs(nonlinear_pred['metrics']['tone/48000/1000/-6/H2']['value']-expected)<.001)
  block('x/0.f')
  reject('reject nonfinite candidate output',lambda:d.predict_tones(project,td/'nonfinite'))
  ok('prediction failure recorded honestly',json.loads((td/'nonfinite/STATUS.json').read_text())['status']=='FAIL')
 return {'status':'PASS','scope':'Synthetic tooling regression only; no hardware gates or model search','checks':checks}
if __name__=='__main__':
 try:print(json.dumps(main(),indent=2))
 except Exception as e:print('FAIL '+str(e),file=sys.stderr);sys.exit(1)
