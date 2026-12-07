#define VDL_RT_GUARD_ONLY
#include "rt_guard.h"
#include "DspCore.h"
static void* volatile sink=nullptr;
int main(int argc,char** argv){
    if(argc>1){auto owner=std::make_unique<int>(7);armed=true;
        if(!std::strcmp(argv[1],"new"))sink=new int[32];
        else if(!std::strcmp(argv[1],"reset"))owner.reset();
        else if(!std::strcmp(argv[1],"malloc"))sink=std::malloc(37);
        armed=false;std::printf("alloc=%lu free=%lu\n",allocations,frees);return allocations||frees?1:0;
    }
    int failures=0;
    for(double sr:{44100.,48000.,88200.,96000.,192000.}){
        vdl_comp::Engine e,ref;e.prepare(sr);ref.prepare(sr);
        float l[8193]{},r[8193]{},a[8193]{},b[8193]{};
        float* ch[]{l,r};float* rc[]{a,b};float p[vdl_comp::kParamCount];
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
        armed=true;
        for(int size:{0,1,17,64,257,8193})for(int nc:{1,2})for(int pass=0;pass<6;++pass){
            for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=pass%2?vdl_comp::kMin[k]:vdl_comp::kMax[k];
            for(int i=0;i<size;++i){l[i]=.3f*std::sin(.031f*i);r[i]=.2f*std::cos(.047f*i);}
            e.process(ch,nc,size,p,pass%3==0);
            for(int c=0;c<nc;++c)for(int i=0;i<size;++i)if(!std::isfinite(ch[c][i]))++failures;
        }
        e.reset();e.reset();
        for(int k=0;k<vdl_comp::kParamCount;++k)p[k]=vdl_comp::kDefault[k];
        for(int size:{1,64,257})for(int nc:{1,2}){
            e.reset();ref.reset();
            for(int j=0;j<5;++j){
                for(int i=0;i<size;++i){l[i]=a[i]=.2f*std::sin(.03f*(i+j*size));r[i]=b[i]=-.5f*l[i];}
                e.process(ch,nc,size,p,false);ref.process(rc,nc,size,p,false);
                if(std::memcmp(l,a,size*sizeof(float))||(nc==2&&std::memcmp(r,b,size*sizeof(float))))++failures;
            }
        }
        e.reset();
        std::fill(l,l+8193,0.f);std::fill(r,r+8193,0.f);e.process(ch,2,8193,p,false);
#ifdef GMK_DK_BRIDGE
        // A biased circuit settles to its operating point by Newton (tol 1e-10 V): residue ~1e-10 is not silence
        // to the bit but is -190 dBFS. A real output DC offset (DC-coupled --out) still fails here.
        for(float x:l)if(!(std::fabs(x)<=1e-6f))++failures;
#else
        for(float x:l)if(x!=0)++failures;
#endif
        // PDC bypass check after all fades have settled; blocks also prime all delay states.
        e.reset();int latency=e.latencySamples();
        if(latency<0||latency>8192)++failures;
        for(int j=0;j<1200;++j){
            for(int i=0;i<64;++i)l[i]=.2f*std::sin(.037f*(j*64+i));
            e.process(ch,1,64,p,true);
            if(j>=1100)for(int i=0;i<64;++i){float want=.2f*std::sin(.037f*(j*64+i-latency));if(l[i]!=want)++failures;}
        }
        armed=false;
        std::printf("rate=%.0f latency=%d accumulated_failures=%d\n",sr,latency,failures);
    }
    std::printf("alloc=%lu free=%lu failures=%d\n",allocations,frees,failures);
    return failures||allocations||frees?1:0;
}
