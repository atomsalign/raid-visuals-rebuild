// Draws a danger zone the way the game does, from the same model and pictures. Seen from above.
#pragma once
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <string>
#include <vector>

struct Zone{
  struct Level{int size=0;std::vector<uint32_t> px;};                          // one size of a picture, colors already times alpha
  struct Picture{std::vector<char> data;std::vector<Level> levels;};
  struct Track{int loop=-1;std::vector<uint32_t> at;std::vector<std::array<float,4>> to;};
  struct Layer{float x0,x1,y0,y1,u0,ux,uy,v0,vx,vy;int picture;bool bone;Track turn,size,see;};
  std::vector<Picture> pictures;std::vector<Layer> layers;bool moving=false;
  float left=0,right=0,back=0,front=0;                                         // what it covers, in yards from the boss
  explicit operator bool()const{return !layers.empty();}

  bool load(const std::vector<char>&d,const std::function<std::vector<char>(const std::string&)>&file){
    auto u=[&](size_t o){uint32_t v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;};auto h=[&](size_t o){int16_t v=0;if(o+2<=d.size())memcpy(&v,&d[o],2);return v;};auto f=[&](size_t o){float v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;};
    layers.clear();pictures.clear();if(d.size()<0x150||memcmp(d.data(),"MD20",4))return false;
    uint32_t nv=u(0x44),vo=u(0x48),nt=u(0x5C),to=u(0x60);if(nv>20000||nt>64||size_t(vo)+48*size_t(nv)>d.size())return false;int only=-1;
    for(uint32_t i=0;i<nt;i++){uint32_t n=u(to+16*i+8),o=u(to+16*i+12);std::string s;if(n<260&&size_t(o)+n<=d.size())s=std::string(&d[o],n).c_str();Picture p;if(!s.empty()){p.data=file(s);if(p.data.size()>1172&&!memcmp(p.data.data(),"BLP2",4)&&p.data[8]==2)only=(int)i;else p.data.clear();}pictures.push_back(std::move(p));}
    if(only<0)return false;
    auto track=[&](size_t q,int count,bool small){Track t;t.loop=h(q+2);uint32_t n=u(q+12),a=u(q+16),v=u(q+24);if(n>5000||u(q+20)<n)return t;for(uint32_t i=0;i<n;i++){t.at.push_back(u(a+4*size_t(i)));std::array<float,4> x{};for(int c=0;c<count;c++)x[c]=small?h(v+2*size_t(i))/32767.f:f(v+4*(size_t(i)*count+c));t.to.push_back(x);}
      if(t.loop>=0)t.loop=t.loop<(int)u(0x14)?(int)u(u(0x18)+4*t.loop):-1;return t;};
    auto quad=[&](uint32_t first,int picture){Layer l{};float x[4],y[4],p[4],q[4];for(int k=0;k<4;k++){size_t o=size_t(vo)+48*size_t(first+k);x[k]=f(o);y[k]=f(o+4);p[k]=f(o+32);q[k]=f(o+36);}
      l.x0=*std::min_element(x,x+4);l.x1=*std::max_element(x,x+4);l.y0=*std::min_element(y,y+4);l.y1=*std::max_element(y,y+4);if(l.x1-l.x0<1e-6f||l.y1-l.y0<1e-6f)return;
      float a1=x[1]-x[0],b1=y[1]-y[0],a2=x[2]-x[0],b2=y[2]-y[0],e=a1*b2-a2*b1;if(std::fabs(e)<1e-9f)return;
      l.ux=((p[1]-p[0])*b2-(p[2]-p[0])*b1)/e;l.uy=((p[2]-p[0])*a1-(p[1]-p[0])*a2)/e;l.u0=p[0]-l.ux*x[0]-l.uy*y[0];l.vx=((q[1]-q[0])*b2-(q[2]-q[0])*b1)/e;l.vy=((q[2]-q[0])*a1-(q[1]-q[0])*a2)/e;l.v0=q[0]-l.vx*x[0]-l.vy*y[0];l.picture=picture;layers.push_back(l);};
    moving=!pictures[0].data.empty();
    if(!moving)for(uint32_t g=0;g+3<nv;g+=4)quad(g,only);
    else{size_t v=u(0x50);uint32_t n=u(v+32),bo=u(v+36);if(n>500)return false;for(uint32_t i=0;i<n;i++){size_t b=size_t(bo)+24*i;int part=h(b+4),pic=h(b+16);if(part<0||4*uint32_t(part)+3>=nv||pic<0||pic>=(int)pictures.size()||pictures[pic].data.empty())continue;size_t was=layers.size();quad(4*part,pic);if(layers.size()==was)continue;
        size_t q=size_t(u(0x38))+108*size_t(part);auto&l=layers.back();l.bone=true;l.turn=track(q+40,4,false);l.size=track(q+68,3,false);l.see=track(size_t(u(0x68))+28*size_t(part),1,true);}}
    if(layers.empty())return false;
    // How far it reaches: draw it small and look
    float m=0;for(auto&l:layers)m=std::max({m,-l.x0,l.x1,-l.y0,l.y1});const int N=240;std::vector<uint32_t> px(N*N);left=right=back=front=0;draw(px.data(),N,N,N,1.f,N/(2*m),0,0,false);int a=N,b=0,c=N,e=0;
    for(int y=0;y<N;y++)for(int x=0;x<N;x++)if((px[y*N+x]>>24)>5){a=std::min(a,x);b=std::max(b,x+1);c=std::min(c,y);e=std::max(e,y+1);}
    if(b<=a)return false;float k=2*m/N;left=m-a*k;right=b*k-m;front=m-c*k;back=e*k-m;return true;}

  const Level*level(Picture&p,float texels)const{                               // the size that fits, as the game picks one
    uint32_t w;memcpy(&w,&p.data[12],4);if(!w||w>4096)return nullptr;int k=0;while(texels*w>1.5f*(1<<k)&&(w>>k)>4)k++;
    if(p.levels.empty())p.levels.resize(16);Level&l=p.levels[k];if(l.size)return&l;uint32_t at,n;memcpy(&at,&p.data[20+4*k],4);memcpy(&n,&p.data[84+4*k],4);int s=int(w>>k),b=std::max(1,s/4);if(!at||n<uint32_t(16*b*b)||size_t(at)+n>p.data.size())return nullptr;
    l.px.assign(size_t(s)*s,0);const unsigned char*d=reinterpret_cast<const unsigned char*>(&p.data[at]);
    for(int y=0;y<b;y++)for(int x=0;x<b;x++,d+=16){int al[8]={d[0],d[1]};if(al[0]>al[1])for(int i=1;i<7;i++)al[i+1]=((7-i)*al[0]+i*al[1])/7;else{for(int i=1;i<5;i++)al[i+1]=((5-i)*al[0]+i*al[1])/5;al[6]=0;al[7]=255;}
      uint64_t ai=0;for(int i=0;i<6;i++)ai|=uint64_t(d[2+i])<<(8*i);int c0=d[8]|d[9]<<8,c1=d[10]|d[11]<<8;int c[4][3];auto un=[](int v,int*o){o[0]=(v>>11)*255/31;o[1]=(v>>5&63)*255/63;o[2]=(v&31)*255/31;};un(c0,c[0]);un(c1,c[1]);for(int i=0;i<3;i++){c[2][i]=(2*c[0][i]+c[1][i])/3;c[3][i]=(c[0][i]+2*c[1][i])/3;}
      uint32_t ci;memcpy(&ci,d+12,4);for(int i=0;i<16;i++){int X=4*x+i%4,Y=4*y+i/4;if(X>=s||Y>=s)continue;int A=al[ai>>(3*i)&7];auto&q=c[ci>>(2*i)&3];l.px[size_t(Y)*s+X]=uint32_t(A)<<24|uint32_t(q[0]*A/255)<<16|uint32_t(q[1]*A/255)<<8|uint32_t(q[2]*A/255);}}
    l.size=s;return&l;}
  static std::array<float,4> value(const Track&t,float ms,std::array<float,4> none){
    if(t.at.empty())return none;if(t.loop>0)ms=std::fmod(ms,(float)t.loop);size_t i=std::upper_bound(t.at.begin(),t.at.end(),(uint32_t)std::max(0.f,ms))-t.at.begin();if(!i)return t.to[0];if(i>=t.at.size())return t.to.back();
    float a=(float)t.at[i-1],b=(float)t.at[i],k=b>a?(ms-a)/(b-a):0;std::array<float,4> o;for(int c=0;c<4;c++)o[c]=t.to[i-1][c]+(t.to[i][c]-t.to[i-1][c])*k;return o;}

  // On top of what is in px. scale: pixels per yard. x and y: the yards in the middle of the picture, to the front and to the left.
  // The front is up, or to the right when lying.
  void draw(uint32_t*px,int stride,int w,int h,float seconds,float scale,float x,float y,bool lying,float fade=1){
    for(auto&l:layers){float see=1,c=1,s=0,size=1;
      if(l.bone){see=value(l.see,seconds*1000,{0,0,0,0})[0];if(see<=.004f)continue;auto q=value(l.turn,seconds*1000,{0,0,0,1});c=1-2*q[2]*q[2];s=2*q[2]*q[3];size=value(l.size,seconds*1000,{1,1,1,1})[0];if(size<1e-4f)continue;}
      auto&p=pictures[l.picture];float k=1/scale;const Level*t=level(p,std::max(std::fabs(l.ux)+std::fabs(l.vx),std::fabs(l.uy)+std::fabs(l.vy))*k/size);if(!t)continue;
      // place on the ground of a pixel: front = f0 + fx*i + fy*j, left = g0 + gx*i + gy*j. Then turned back into the drawing of this layer
      float f0,fx,fy,g0,gx,gy;if(lying){f0=x+(.5f-w/2.f)*k;fx=k;fy=0;g0=y+(h/2.f-.5f)*k;gx=0;gy=-k;}else{f0=x+(h/2.f-.5f)*k;fx=0;fy=-k;g0=y+(w/2.f-.5f)*k;gx=-k;gy=0;}
      float a0=(f0*c+g0*s)/size,ax=(fx*c+gx*s)/size,ay=(fy*c+gy*s)/size,b0=(g0*c-f0*s)/size,bx=(gx*c-fx*s)/size,by=(gy*c-fy*s)/size;int N=t->size,op=int(see*fade*256+.5f);
      float du=(ax*l.ux+bx*l.uy)*N,dv=(ax*l.vx+bx*l.vy)*N;
      for(int j=0;j<h;j++){float A=a0+ay*j,B=b0+by*j,lo=0,hi=(float)w;
        auto cut=[&](float v,float d,float m,float n){if(std::fabs(d)<1e-9f){if(v<m||v>=n)hi=-1;return;}float p1=(m-v)/d,p2=(n-v)/d;if(p1>p2)std::swap(p1,p2);lo=std::max(lo,p1);hi=std::min(hi,p2);};
        cut(A,ax,l.x0,l.x1);cut(B,bx,l.y0,l.y1);int i=(int)std::ceil(lo),e=std::min(w,(int)std::ceil(hi));if(i>=e)continue;
        float a=A+ax*i,b=B+bx*i,U=(l.u0+l.ux*a+l.uy*b)*N-.5f,V=(l.v0+l.vx*a+l.vy*b)*N-.5f;int uu=int(U*4096),vv=int(V*4096),iu=int(du*4096),iv=int(dv*4096);uint32_t*o=px+size_t(j)*stride+i;const int top=(N-1)*4096;
        for(;i<e;i++,o++,uu+=iu,vv+=iv){int q=std::min(std::max(uu,0),top),r=std::min(std::max(vv,0),top),X=q>>12,Y=r>>12,X1=std::min(X+1,N-1),Y1=std::min(Y+1,N-1),m=(q&4095)>>4,n=(r&4095)>>4;
          const uint32_t*r0=&t->px[size_t(Y)*N],*r1=&t->px[size_t(Y1)*N];uint32_t p00=r0[X],p10=r0[X1],p01=r1[X],p11=r1[X1];if(!(p00|p10|p01|p11))continue;
          auto mix=[](uint32_t v,uint32_t w,int k){uint32_t a=v&0xFF00FF,b=v>>8&0xFF00FF,c=w&0xFF00FF,d=w>>8&0xFF00FF;return ((a*(256-k)+c*k)>>8&0xFF00FF)|((b*(256-k)+d*k)&0xFF00FF00);};
          uint32_t v=mix(mix(p00,p10,m),mix(p01,p11,m),n);if(op<256)v=mix(0,v,op);uint32_t keep=256-(v>>24)-(v>>31);uint32_t z=*o;*o=v+(((z&0xFF00FF)*keep>>8&0xFF00FF)|((z>>8&0xFF00FF)*keep&0xFF00FF00));}}}}
};
