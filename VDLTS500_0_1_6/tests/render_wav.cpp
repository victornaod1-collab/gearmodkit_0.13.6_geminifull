// Offline transport only. fread/fwrite occur outside the engine's audio call tree.
#include "DspCore.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
int main(int argc,char** argv){
#ifdef _WIN32
    if(_setmode(_fileno(stdin),_O_BINARY)==-1||_setmode(_fileno(stdout),_O_BINARY)==-1)return 2;
#endif
    if(argc<2)return 2;const double sr=std::atof(argv[1]);if(!std::isfinite(sr)||sr<44100||sr>192000)return 2;
    vdl::Targets t;
    for(int i=2;i<argc;++i){const char* eq=std::strchr(argv[i],'=');char* end=nullptr;const float v=eq?std::strtof(eq+1,&end):NAN;
        if(!eq||!end||end==eq+1||*end||!std::isfinite(v))return 2;const std::string k(argv[i],(size_t)(eq-argv[i]));
        if(k=="drive"&&v>=-24&&v<=36)t.driveDb=v;
        else if(k=="output"&&v>=-48&&v<=24)t.outputDb=v;
        else if(k=="mode"&&v==(int)v&&v>=0&&v<vdl::kModes)t.mode=(int)v;
        else if(k=="speed"&&v==(int)v&&v>=0&&v<=2)t.speed=(int)v;   // TS500: 0 = 7.5", 1 = 15", 2 = 30"
        else if(k=="eq"&&v==(int)v&&v>=0&&v<=2)t.eq=(int)v;         // TS500: 0 = EQ-, 1 = EQ~, 2 = EQ+
        else if(k=="bypass"&&(v==0||v==1))t.bypass=v==1;
        else if(k=="measurement"&&(v==0||v==1))t.measurement=v==1;
        else return 2;
    }
    vdl::Engine engine;engine.prepare(sr);float l[4096];float* ch[]={l};size_t n;
    while((n=std::fread(l,sizeof(float),4096,stdin))){engine.process(ch,1,(int)n,t);for(size_t i=0;i<n;++i)if(!std::isfinite(l[i]))return 2;
        if(std::fwrite(l,sizeof(float),n,stdout)!=n)return 2;}
    return std::ferror(stdin)||std::fflush(stdout)?2:0;
}
