#pragma once
#include <iterator>
#include <limits>
namespace vdl_comp {
inline constexpr int kParamCount=8;
inline constexpr const char* kId[]={"drive","output","mix","threshold","ratio","attack","release","knee"};
inline constexpr const char* kName[]={"Drive dB","Output dB","Mix","Threshold dB","Ratio","Attack ms","Release ms","Knee dB"};
inline constexpr float kMin[]={-24,-48,0,-60,1,.1f,5,0},kMax[]={24,24,1,0,20,200,3000,24},kDefault[]={0,0,1,-18,4,10,100,6},kStep[]={.1f,.1f,.001f,.1f,.01f,.1f,1,.1f};

static_assert(kParamCount>0 && kParamCount<=64,"Use 1..64 parameters");
static_assert(std::size(kId)==kParamCount && std::size(kName)==kParamCount && std::size(kMin)==kParamCount && std::size(kMax)==kParamCount && std::size(kDefault)==kParamCount && std::size(kStep)==kParamCount,"Parameter arrays must have identical lengths");
constexpr bool sameId(const char* a,const char* b){while(*a&&*b){if(*a++!=*b++)return false;}return *a==*b;}
constexpr bool finiteParam(float x){return x<=std::numeric_limits<float>::max() && x>=-std::numeric_limits<float>::max();}
constexpr bool validParams(){
 for(int i=0;i<kParamCount;++i){
  if(!kId[i]||!*kId[i]||!kName[i]||!*kName[i]||sameId(kId[i],"bypass"))return false;
  for(int j=0;j<i;++j)if(sameId(kId[i],kId[j]))return false;
  if(!finiteParam(kMin[i])||!finiteParam(kMax[i])||!finiteParam(kDefault[i])||!finiteParam(kStep[i])||!(kMin[i]<kMax[i])||kDefault[i]<kMin[i]||kDefault[i]>kMax[i]||kStep[i]<0)return false;
 }return true;
}
static_assert(validParams(),"Invalid parameter ID/range/default/step; bypass is reserved");
}
