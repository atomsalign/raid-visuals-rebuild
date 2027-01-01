// Gives a picture its smaller copies. A .blp normally holds the same picture in every smaller size. On low Texture Detail
// the game starts at the second size, so a picture without copies shows as colored noise. The picture itself stays the same.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <vector>
namespace picture{
typedef uint32_t u32;typedef std::array<float,4> Color;typedef std::vector<Color> Pixels;
inline u32 at(const std::vector<char>&d,size_t o){u32 v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;}
inline int kind(const std::vector<char>&d){int bits=(unsigned char)d[9],a=(unsigned char)d[10];return bits<=1?1:a==7?5:a==1?3:a==0?1:0;}   // DXT1, 3 or 5
// Looks at the first 148 bytes only. True for a compressed picture with one size where there should be more.
inline bool lacksCopies(const std::vector<char>&d){
  if(d.size()<148||memcmp(d.data(),"BLP2",4)||at(d,4)!=1||d[8]!=2||!kind(d))return false;
  u32 w=at(d,12),h=at(d,16);if(w<4||h<4||w>4096||h>4096||(w&(w-1))||(h&(h-1)))return false;
  return at(d,20)>=148&&at(d,84)==w/4*(h/4)*(kind(d)==1?8:16)&&!at(d,88);}
inline std::array<Color,4> palette(unsigned a,unsigned b,bool four){auto c=[](unsigned v){return Color{float((v>>11)*255/31.),float((v>>5&63)*255/63.),float((v&31)*255/31.),255};};
  std::array<Color,4> p{c(a),c(b),Color{},Color{}};for(int k=0;k<3;k++){p[2][k]=four?(2*p[0][k]+p[1][k])/3:(p[0][k]+p[1][k])/2;p[3][k]=four?(p[0][k]+2*p[1][k])/3:0;}p[2][3]=255;p[3][3]=four?255.f:0.f;return p;}
inline std::array<float,8> alphas(int a,int b){std::array<float,8> t{float(a),float(b)};for(int i=1;i<7;i++)t[i+1]=a>b?((7-i)*a+i*b)/7.f:i<5?((5-i)*a+i*b)/5.f:i==5?0.f:255.f;return t;}
inline Pixels unpack(const unsigned char*s,u32 w,u32 h,int dxt){Pixels o((size_t)w*h);
  for(u32 y=0;y<h;y+=4)for(u32 x=0;x<w;x+=4){float al[16];for(float&v:al)v=255;
      if(dxt==3)for(int i=0;i<16;i++)al[i]=(s[i/2]>>(i%2*4)&15)*17.f;
      if(dxt==5){auto t=alphas(s[0],s[1]);uint64_t b=0;memcpy(&b,s+2,6);for(int i=0;i<16;i++)al[i]=t[b>>(3*i)&7];}
      if(dxt!=1)s+=8;
      unsigned a=s[0]|s[1]<<8,b=s[2]|s[3]<<8;auto p=palette(a,b,dxt!=1||a>b);
      for(int i=0;i<16;i++){Color c=p[s[4+i/4]>>(i%4*2)&3];if(dxt!=1)c[3]=al[i];o[(size_t)(y+i/4)*w+x+i%4]=c;}s+=8;}
  return o;}
// The average of each group of pixels. What is see-through does not count for the color, so edges stay clean.
inline Pixels half(const Pixels&s,u32 w,u32 h){u32 nw=w>1?w/2:1,nh=h>1?h/2:1,sx=w/nw,sy=h/nh;Pixels o((size_t)nw*nh);
  for(u32 y=0;y<nh;y++)for(u32 x=0;x<nw;x++){Color c{},flat{};for(u32 j=0;j<sy;j++)for(u32 i=0;i<sx;i++){auto&p=s[(size_t)(y*sy+j)*w+x*sx+i];for(int k=0;k<3;k++){c[k]+=p[k]*p[3];flat[k]+=p[k];}c[3]+=p[3];}
      for(int k=0;k<3;k++)c[k]=c[3]>0?c[k]/c[3]:flat[k]/(sx*sy);
      c[3]/=sx*sy;o[(size_t)y*nw+x]=c;}
  return o;}
inline std::vector<char> pack(const Pixels&s,u32 w,u32 h,int dxt,bool holes){std::vector<char> o;
  for(u32 y=0;y<h;y+=4)for(u32 x=0;x<w;x+=4){Color p[16];for(int i=0;i<16;i++)p[i]=s[(size_t)((y+i/4)%h)*w+(x+i%4)%w];
      if(dxt==3)for(int i=0;i<16;i+=2)o.push_back(char(int(p[i][3]/17+.5f)|int(p[i+1][3]/17+.5f)<<4));
      if(dxt==5){float lo=255,hi=0;for(auto&c:p){lo=std::min(lo,c[3]);hi=std::max(hi,c[3]);}int a=int(hi+.5f),b=int(lo+.5f);auto t=alphas(a,b);uint64_t bits=0;
        for(int i=0;i<16;i++){int best=0;for(int k=1;k<8&&a>b;k++)if(std::abs(t[k]-p[i][3])<std::abs(t[best]-p[i][3]))best=k;bits|=uint64_t(best)<<(3*i);}
        o.push_back((char)a);o.push_back((char)b);for(int i=0;i<6;i++)o.push_back(char(bits>>(8*i)));}
      // The two colors of a block lie at the ends of the line that runs through its pixels
      bool clear=false;float mid[3]{},n=0;for(auto&c:p){if(holes&&c[3]<128){clear=true;continue;}n++;for(int k=0;k<3;k++)mid[k]+=c[k];}
      unsigned a=0,b=0;
      if(n>0){for(float&v:mid)v/=n;float m[3][3]{};for(auto&c:p)if(!(holes&&c[3]<128))for(int i=0;i<3;i++)for(int k=0;k<3;k++)m[i][k]+=(c[i]-mid[i])*(c[k]-mid[k]);
        float v[3]={m[0][0]+1,m[1][1]+1,m[2][2]+1};{int big=m[1][1]>m[0][0]?1:0;if(m[2][2]>m[big][big])big=2;for(int k=0;k<3;k++)v[k]=m[big][k];}
        for(int r=0;r<8;r++){float q[3],l=0;for(int i=0;i<3;i++){q[i]=m[i][0]*v[0]+m[i][1]*v[1]+m[i][2]*v[2];l=std::max(l,std::abs(q[i]));}for(int i=0;i<3;i++)v[i]=l>0?q[i]/l:0;}
        float len=v[0]*v[0]+v[1]*v[1]+v[2]*v[2],lo=0,hi=0;if(len>0)for(auto&c:p)if(!(holes&&c[3]<128)){float d=((c[0]-mid[0])*v[0]+(c[1]-mid[1])*v[1]+(c[2]-mid[2])*v[2])/len;lo=std::min(lo,d);hi=std::max(hi,d);}
        auto end=[&](float d){auto q=[&](int k,int top){float z=(mid[k]+d*v[k])*top/255+.5f;return unsigned(z<0?0:z>top?top:z);};return q(0,31)<<11|q(1,63)<<5|q(2,31);};a=end(hi);b=end(lo);}
      if(clear?a>b:a<b)std::swap(a,b);
      auto t=palette(a,b,dxt!=1||a>b);int count=dxt==1&&a<=b?3:4;if(a==b)count=1;
      for(unsigned q:{a,b}){o.push_back(char(q));o.push_back(char(q>>8));}
      for(int j=0;j<4;j++){int bits=0;for(int i=0;i<4;i++){auto&c=p[j*4+i];int best=0;float least=1e9f;if(holes&&c[3]<128)best=3;else for(int k=0;k<count;k++){float e=0;for(int z=0;z<3;z++)e+=(t[k][z]-c[z])*(t[k][z]-c[z]);if(e<least){least=e;best=k;}}bits|=best<<(2*i);}o.push_back((char)bits);}}
  return o;}
// The same file with the copies added. Returns nothing when the file is cut short.
inline std::vector<char> withCopies(const std::vector<char>&d){if(!lacksCopies(d))return{};
  u32 w=at(d,12),h=at(d,16),from=at(d,20),n=at(d,84);if(from>d.size()||n>d.size()-from)return{};
  int dxt=kind(d);bool holes=dxt==1&&d[9];Pixels p=unpack((const unsigned char*)&d[from],w,h,dxt);
  std::vector<char> o(d.begin(),d.begin()+from);o.insert(o.end(),d.begin()+from,d.begin()+from+n);o[11]=1;
  for(int i=1;i<16;i++){u32 pos=0,len=0;if(w>1||h>1){p=half(p,w,h);w=w>1?w/2:1;h=h>1?h/2:1;auto b=pack(p,w,h,dxt,holes);pos=(u32)o.size();len=(u32)b.size();o.insert(o.end(),b.begin(),b.end());}
    memcpy(&o[20+4*i],&pos,4);memcpy(&o[84+4*i],&len,4);}
  return o;}
}
