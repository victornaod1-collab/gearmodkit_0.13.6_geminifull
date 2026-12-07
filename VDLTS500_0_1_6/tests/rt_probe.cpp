// Thread-local accounting: preparation and command-line I/O are outside the guarded interval.
#include <atomic>
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <cmath>
#include <new>
#include <memory>
#ifdef _WIN32
#include <malloc.h>
#endif
static thread_local bool armed=false;
static thread_local unsigned long allocations=0,frees=0;
static void hit() noexcept {if(armed)++allocations;}
static void release() noexcept {if(armed)++frees;}
void* operator new(std::size_t n){hit();if(auto* p=std::malloc(n?n:1))return p;throw std::bad_alloc();}
void* operator new[](std::size_t n){return ::operator new(n);}
void* operator new(std::size_t n,const std::nothrow_t&) noexcept {try{return ::operator new(n);}catch(...){return nullptr;}}
void* operator new[](std::size_t n,const std::nothrow_t& t) noexcept{return ::operator new(n,t);}
void operator delete(void* p) noexcept{release();std::free(p);}
void operator delete[](void* p) noexcept{::operator delete(p);}
void operator delete(void* p,std::size_t) noexcept{::operator delete(p);}
void operator delete[](void* p,std::size_t) noexcept{::operator delete(p);}
void operator delete(void* p,const std::nothrow_t&) noexcept{::operator delete(p);}
void operator delete[](void* p,const std::nothrow_t&) noexcept{::operator delete(p);}
void* operator new(std::size_t n,std::align_val_t a){
    hit();void* p=nullptr;
#ifdef _WIN32
    p=_aligned_malloc(n?n:1,(size_t)a);
#else
    if(posix_memalign(&p,(size_t)a,n?n:1))p=nullptr;
#endif
    if(!p)throw std::bad_alloc();return p;
}
void* operator new[](std::size_t n,std::align_val_t a){return ::operator new(n,a);}
void* operator new(std::size_t n,std::align_val_t a,const std::nothrow_t&) noexcept {try{return ::operator new(n,a);}catch(...){return nullptr;}}
void* operator new[](std::size_t n,std::align_val_t a,const std::nothrow_t& t) noexcept{return ::operator new(n,a,t);}
void operator delete(void* p,std::align_val_t) noexcept {release();
#ifdef _WIN32
    _aligned_free(p);
#else
    std::free(p);
#endif
}
void operator delete[](void* p,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete(void* p,std::size_t,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete[](void* p,std::size_t,std::align_val_t a) noexcept{::operator delete(p,a);}
void operator delete(void* p,std::align_val_t a,const std::nothrow_t&) noexcept{::operator delete(p,a);}
void operator delete[](void* p,std::align_val_t a,const std::nothrow_t&) noexcept{::operator delete(p,a);}
#ifdef VDL_WRAP_C_HEAP
extern "C" {
void* __real_malloc(size_t);void* __real_calloc(size_t,size_t);void* __real_realloc(void*,size_t);void __real_free(void*);
void* __wrap_malloc(size_t n){hit();return __real_malloc(n);}
void* __wrap_calloc(size_t n,size_t s){hit();return __real_calloc(n,s);}
void* __wrap_realloc(void* p,size_t n){hit();return __real_realloc(p,n);}
void __wrap_free(void* p){release();__real_free(p);}
}
#endif
#ifndef VDL_RT_GUARD_ONLY
#include "DspCore.h"
static void* volatile sink=nullptr;
int main(int argc,char** argv){
    // These deliberate violations test the instrumentation, not the DSP implementation.
    if(argc>1){auto owner=std::make_unique<int>(7);armed=true;
        if(!std::strcmp(argv[1],"new")){sink=new int[32];}
        else if(!std::strcmp(argv[1],"reset")){owner.reset();}
        else if(!std::strcmp(argv[1],"malloc")){sink=std::malloc(37);}
        armed=false;std::printf("alloc=%lu free=%lu\n",allocations,frees);return allocations||frees?1:0;
    }
    double checksum=0;
    for(double rate:{44100.,48000.,96000.,192000.}){
        vdl::Engine engine;engine.prepare(rate);float l[8193]{},r[8193]{};float* ch[]={l,r};
        armed=true;
        for(int size:{0,1,17,64,257,8193})for(int channels:{1,2})for(int m=0;m<vdl::kModes;++m)for(int b=0;b<8;++b){
            for(int i=0;i<size;++i)l[i]=r[i]=(float)(0.8*std::sin(0.031*(i+b*size)));
            vdl::Targets t;t.driveDb=b%2?36:-24;t.outputDb=b%2?6:-12;t.mode=m;t.bypass=b%3==0;t.measurement=b%2==0;
            engine.process(ch,channels,size,t);if(size)checksum+=l[size-1]+r[0];
            for(int c=0;c<channels;++c)for(int i=0;i<size;++i)if(!std::isfinite(ch[c][i]))return 3;
        }
        armed=false;
    }
    std::printf("alloc=%lu free=%lu finite checksum=%.9g\n",allocations,frees,checksum);
    return allocations||frees||!std::isfinite(checksum)?1:0;
}
#endif
