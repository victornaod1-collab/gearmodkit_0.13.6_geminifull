#include "DspCore.h"
#include <memory>
#ifdef _WIN32
#define API extern "C" __declspec(dllexport)
#else
#define API extern "C"
#endif
API void* probeCreate(double sr,int block){try{auto e=std::make_unique<vdl_comp::Engine>();e->prepare(sr,block);return e.release();}catch(...){return nullptr;}}
API int probeLatency(void* h){return static_cast<vdl_comp::Engine*>(h)->latencySamples();}
API int probeProcess(void* h,float* l,float* r,int nc,int n,const float* p,int bypass){
 if(!h||nc<1||nc>2||n<0||n>4096)return 2;
 float* ch[]{l,r};static_cast<vdl_comp::Engine*>(h)->process(ch,nc,n,p,bypass!=0);return 0;
}
API void probeFree(void* h){delete static_cast<vdl_comp::Engine*>(h);}

// Parameter metadata comes from the exact Params.h compiled with the candidate.
API int probeParamCount(){return vdl_comp::kParamCount;}
API const char* probeParamId(int i){return vdl_comp::kId[i];}
API float probeParamMin(int i){return vdl_comp::kMin[i];}
API float probeParamMax(int i){return vdl_comp::kMax[i];}
API float probeParamDefault(int i){return vdl_comp::kDefault[i];}
