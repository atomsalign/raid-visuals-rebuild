// The window. Everything in it is drawn here, so it looks the same on every Windows. The patching itself is in rebuild.cpp.
#include <winsock2.h>
#include <windows.h>
#include <windowsx.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <dwmapi.h>
#include <algorithm>
using std::min;using std::max;
#include <gdiplus.h>
#include <atomic>
#include <cstdio>
#include <fstream>
#include <map>
#include <memory>
#include <sstream>
#include <thread>
#include "StormLib.h"
#include "engine.h"
#include "update.h"
#include "zone.h"
#include "window/plates.h"
namespace fs=std::filesystem;namespace gp=Gdiplus;
using std::string;using std::wstring;using std::vector;using std::function;

static const wchar_t*TITLE=L"Raid visuals rebuild",*GITHUB=L"https://github.com/atomsalign/raid-visuals-rebuild";
static string graphics=VERSION;        // the version of raid-visuals-assets.mpq, which can be newer than the program

static wstring wide(const string&s){int n=MultiByteToWideChar(CP_UTF8,0,s.data(),(int)s.size(),nullptr,0);wstring o(n,0);MultiByteToWideChar(CP_UTF8,0,s.data(),(int)s.size(),&o[0],n);return o;}
static string narrow(const wstring&s){int n=WideCharToMultiByte(CP_UTF8,0,s.data(),(int)s.size(),nullptr,0,nullptr,nullptr);string o(n,0);WideCharToMultiByte(CP_UTF8,0,s.data(),(int)s.size(),&o[0],n,nullptr,nullptr);return o;}
static string low(string s){for(auto&c:s)c=(char)tolower((unsigned char)c);return s;}

// ---- what is remembered, in settings.txt next to the program

struct State{
  bool chinese=false,danger=true,birds=false,moving=true,sameSize=false,tested=false,undone=false;string loader,print,choices,seen,with,cls="druid";struct{string print,choices,with;bool tested=false;}before;std::set<string> off;fs::path game;std::map<string,string> tests;
}st;
static fs::path home;static HWND win;
static fs::path settingsFile(){return home/"settings.txt";}
static void saveState(){std::ofstream f(settingsFile());auto b=[&](const char*k,bool v){f<<k<<"="<<(v?"yes":"no")<<"\n";};f<<"language="<<(st.chinese?"zh":"en")<<"\n";b("danger zones",st.danger);b("chicken mounts",st.birds);b("moving",st.moving);b("same size",st.sameSize);b("test patch",st.tested);b("undone",st.undone);b("before test",st.before.tested);f<<"before files="<<st.before.print<<"\nbefore choices="<<st.before.choices<<"\nbefore with="<<st.before.with<<"\n";
  f<<"off=";for(auto&x:st.off)f<<x<<",";f<<"\nstart with="<<st.loader<<"\ngame="<<st.game.string()<<"\nlast files="<<st.print<<"\nlast choices="<<st.choices<<"\nseen="<<st.seen<<"\npatched with="<<st.with<<"\nclass="<<st.cls<<"\n";for(auto&t:st.tests)f<<"test "<<t.first<<"="<<t.second<<"\n";}
static void loadState(){st.chinese=PRIMARYLANGID(GetUserDefaultUILanguage())==LANG_CHINESE;std::ifstream f(settingsFile());string l;while(std::getline(f,l)){if(!l.empty()&&l.back()=='\r')l.pop_back();size_t k=l.find('=');if(k==string::npos)continue;string a=l.substr(0,k),v=l.substr(k+1);bool y=v=="yes";
    if(a=="language")st.chinese=v=="zh";else if(a=="danger zones")st.danger=y;else if(a=="chicken mounts")st.birds=y;else if(a=="moving")st.moving=y;else if(a=="same size")st.sameSize=y;else if(a=="test patch")st.tested=y;else if(a=="undone")st.undone=y;else if(a=="before test")st.before.tested=y;else if(a=="before files")st.before.print=v;else if(a=="before choices")st.before.choices=v;else if(a=="before with")st.before.with=v;else if(a=="start with")st.loader=v;else if(a=="game")st.game=v;else if(a=="last files")st.print=v;else if(a=="last choices")st.choices=v;else if(a=="seen")st.seen=v;else if(a=="patched with")st.with=v;
    else if(a=="class")st.cls=v;else if(a.rfind("test ",0)==0)st.tests[a.substr(5)]=v;else if(a=="off"){std::istringstream in(v);string w;while(std::getline(in,w,','))if(findWarning(w))st.off.insert(w);}}}
static wstring T(const char*en,const char*zh){return wide(st.chinese?zh:en);}
static wstring T(const Both&b){return wide(st.chinese?b.zh:b.en);}
static const vector<Raid>&raids(){return visuals().raids;}

// ---- chicken-mounts.txt, the same file you can change by hand

struct Mount{size_t line;string name;int group;char sign;};struct Group{size_t line;string name;bool on;};
static vector<string> mountLines;static vector<Mount> mounts;static vector<Group> groups;
static fs::path mountFile(){return home/"chicken-mounts.txt";}
static void readMounts(){mountLines.clear();mounts.clear();groups.clear();std::ifstream f(mountFile(),std::ios::binary);string l;while(std::getline(f,l)){if(!l.empty()&&l.back()=='\r')l.pop_back();size_t n=mountLines.size();mountLines.push_back(l);size_t a=l.find_first_not_of(" \t\xef\xbb\xbf");if(a==string::npos)continue;
    if(l[a]=='['){size_t e=l.rfind(']');if(e==string::npos)continue;string w=low(l.substr(e+1));w.erase(0,w.find_first_not_of(" \t")==string::npos?w.size():w.find_first_not_of(" \t"));groups.push_back({n,l.substr(a+1,e-a-1),w.rfind("on",0)==0});continue;}
    size_t p=l.rfind('|');if(p==string::npos||groups.empty())continue;char s=l[a]=='#'||l[a]=='+'?l[a]:' ';string t=l.substr(s==' '?a:a+1,p-(s==' '?a:a+1));t.erase(0,std::min(t.size(),t.find_first_not_of(" \t")));t.erase(t.find_last_not_of(" \t")+1);if(!t.empty())mounts.push_back({n,t,(int)groups.size()-1,s});}}
static bool isBird(const Mount&m){return m.sign=='+'||(m.sign==' '&&groups[m.group].on);}
static void sign(Mount&m,char c){string&l=mountLines[m.line];size_t a=l.find_first_not_of(" \t");if(l[a]=='#'||l[a]=='+')l.erase(a,1);size_t b=l.find_first_not_of(" \t");l.erase(0,b);if(c!=' ')l=string(1,c)+" "+l;m.sign=c;}
static void writeMounts(){std::ofstream f(mountFile(),std::ios::binary);for(auto&l:mountLines)f<<l<<"\r\n";}

// ---- the game folder: is the patch still right for these files?

static uint64_t mix(uint64_t h,const void*p,size_t n){auto*b=(const unsigned char*)p;while(n--){h^=*b++;h*=1099511628211ull;}return h;}
static uint64_t hashFile(uint64_t h,const fs::path&p,bool whole){std::ifstream f(p,std::ios::binary);f.seekg(0,std::ios::end);long long n=f.tellg();h=mix(h,&n,8);vector<char> b(whole?(size_t)std::max(0ll,n):65536);auto part=[&](long long at){f.clear();f.seekg(at);f.read(b.data(),b.size());h=mix(h,b.data(),(size_t)f.gcount());};if(n>0){part(0);if(!whole&&n>(long long)b.size())part(n-(long long)b.size());}return h;}
// Size, start and end of every .mpq: enough to notice an update, without reading gigabytes.
static string fingerprint(){fs::path data=findData(st.game);if(data.empty())return"";vector<fs::path> v;std::error_code ec;for(auto&e:fs::directory_iterator(data,ec))if(low(e.path().extension().string())==".mpq")v.push_back(e.path());std::sort(v.begin(),v.end());
  uint64_t h=14695981039346656037ull;bool have=false;for(auto&p:v){string n=low(p.filename().string());have|=n=="patch-o.mpq";h=mix(h,n.data(),n.size());h=hashFile(h,p,false);}if(!have)return"";bool big=usesLargePictures(data.parent_path());h=mix(h,&big,1);h=mix(h,graphics.data(),graphics.size());h=hashFile(h,home/"raid-visuals-assets.mpq",false);char o[32];snprintf(o,sizeof o,"%016llx",(unsigned long long)h);return o;}
static string choices(){string s=string(st.danger?"zones":"")+(st.birds?" birds":"");if(st.danger){s+=st.moving?" moving":" still";if(st.sameSize)s+=" size";for(auto&x:st.off)s+=" -"+x;}if(st.birds){char o[32];snprintf(o,sizeof o," %016llx",(unsigned long long)hashFile(14695981039346656037ull,mountFile(),true));s+=o;}return s;}
static bool fresh=false,current=false;     // never patched with this program; the files are the ones of the last time
static fs::path root(){fs::path d=findData(st.game);return d.empty()?d:d.parent_path();}
static bool hasBackup(){std::error_code ec;fs::path d=findData(st.game);if(d.empty())return false;for(auto&e:fs::directory_iterator(d.parent_path()/"Raid visuals backup",ec))if(e.path().filename().string().rfind("patch-O 2",0)==0)return true;return false;}
static bool backup=false,sharp=false;
static void lookAtGame(){sharp=usesLargePictures(root());backup=hasBackup();string p=fingerprint();fresh=st.print.empty();current=!fresh&&p==st.print;}
static bool dirty(){return choices()!=st.choices;}
static vector<string> loaders(){vector<string> v;std::map<string,string> have;std::error_code ec;fs::path r=root();if(r.empty())return v;for(auto&e:fs::directory_iterator(r,ec)){string n=e.path().filename().string();have[low(n)]=n;}for(const char*k:{"vanillafixes.exe","wow_tweaked.exe","wow.exe"})if(have.count(k))v.push_back(have[k]);
  if(!st.loader.empty()&&std::find(v.begin(),v.end(),st.loader)==v.end()&&fs::exists(fs::path(st.loader).is_absolute()?fs::path(st.loader):r/st.loader,ec))v.push_back(st.loader);return v;}
static string loader(){auto v=loaders();if(std::find(v.begin(),v.end(),st.loader)!=v.end())return st.loader;return v.empty()?"":v[0];}
static wstring fileName(const string&p){return wide(fs::path(p).filename().string());}

// ---- drawing. All positions are for a normal screen, `S` makes them larger on a sharp one

typedef uint32_t Col;
static const Col BG=0x0F2624,BAR=0x17332F,LINE=0x2B4A45,TEXT=0xEAF0E6,HEAD=0xF4EFDC,SOFT=0xA9BFB4,GOLD=0xE9C36B,INK=0x17241F,EDGE=0x6F8F86,PANEL=0x1D3D37,WARN=0xF1C9A0;
constexpr int W=880,H=560;static double S=1;
struct Canvas{HDC dc=nullptr;HBITMAP bmp=nullptr;uint32_t*px=nullptr;int w=0,h=0;void make(int a,int b){if(bmp){DeleteDC(dc);DeleteObject(bmp);}w=a;h=b;BITMAPINFO i{};i.bmiHeader={sizeof(BITMAPINFOHEADER),a,-b,1,32,BI_RGB,0,0,0,0,0};dc=CreateCompatibleDC(nullptr);bmp=CreateDIBSection(dc,&i,DIB_RGB_COLORS,(void**)&px,nullptr,0);SelectObject(dc,bmp);SetBkMode(dc,TRANSPARENT);}};
static Canvas page,back;static std::unique_ptr<gp::Graphics> G;
static double ox=0,oy=0;                                      // the shift of a list that is scrolled
struct Box{double x,y,w,h;};
static gp::RectF R(Box b){return gp::RectF(float((b.x+ox)*S),float((b.y+oy)*S),float(b.w*S),float(b.h*S));}
static gp::Color C(Col c,int a=255){return gp::Color(a,c>>16&255,c>>8&255,c&255);}
static void rounded(gp::GraphicsPath&p,gp::RectF r,float q){q=std::min({q,r.Width/2,r.Height/2});if(q<=0){p.AddRectangle(r);return;}float d=2*q;p.AddArc(r.X,r.Y,d,d,180,90);p.AddArc(r.GetRight()-d,r.Y,d,d,270,90);p.AddArc(r.GetRight()-d,r.GetBottom()-d,d,d,0,90);p.AddArc(r.X,r.GetBottom()-d,d,d,90,90);p.CloseFigure();}
static void fill(Box b,Col c,double q=0,int a=255){gp::GraphicsPath p;gp::SolidBrush u(C(c,a));if(q){rounded(p,R(b),float(q*S));G->FillPath(&u,&p);}else{auto r=R(b);G->SetSmoothingMode(gp::SmoothingModeNone);G->FillRectangle(&u,gp::RectF(std::round(r.X),std::round(r.Y),std::round(r.Width),std::max(1.f,std::round(r.Height))));G->SetSmoothingMode(gp::SmoothingModeAntiAlias);}}
static void frame(Box b,Col c,double q,double w=1){gp::GraphicsPath p;auto r=R(b);float t=float(w*S)/2;r.Inflate(-t,-t);rounded(p,r,float(q*S));gp::Pen n(C(c),float(w*S));G->DrawPath(&n,&p);}
static void line(double x,double y,double w){fill({x,y,w,1},LINE);}

enum Face{HEADING,PLAIN,MEDIUM,BOLD};
static HFONT font(Face f,double size){static std::map<std::tuple<int,int,bool>,HFONT> all;int px=(int)std::lround(size*S);auto&h=all[{f,px,st.chinese}];if(h)return h;LOGFONTW l{};l.lfHeight=-px;l.lfQuality=CLEARTYPE_QUALITY;l.lfCharSet=DEFAULT_CHARSET;
  if(st.chinese){l.lfWeight=f==PLAIN?FW_NORMAL:f==MEDIUM?FW_NORMAL:FW_BOLD;l.lfHeight=-(int)std::lround(std::max(12.,size*(f==HEADING?.82:.86))*S);wcscpy(l.lfFaceName,L"Microsoft YaHei UI");}
  else{l.lfWeight=f==BOLD?FW_BOLD:f==MEDIUM?FW_MEDIUM:FW_NORMAL;wcscpy(l.lfFaceName,f==HEADING?L"Marcellus":f==MEDIUM?L"Raid Visuals Sans Medium":L"Raid Visuals Sans");}
  return h=CreateFontIndirectW(&l);}
static double textWidth(const wstring&s,Face f,double size){SelectObject(page.dc,font(f,size));SIZE z{};GetTextExtentPoint32W(page.dc,s.c_str(),(int)s.size(),&z);return z.cx/S;}
enum Align{LEFT,CENTER,RIGHT,WRAP};
static double write(double x,double y,const wstring&s,Face f,double size,Col c,double w=0,Align a=LEFT){G->Flush(gp::FlushIntentionSync);SelectObject(page.dc,font(f,size));SetTextColor(page.dc,RGB(c>>16&255,c>>8&255,c&255));double lh=size*1.36;RECT r{(LONG)std::lround((x+ox)*S),(LONG)std::lround((y+oy)*S),(LONG)std::lround((x+ox+(w?w:2000))*S),(LONG)std::lround((y+oy+(a==WRAP?200:lh))*S)};
  DrawTextW(page.dc,s.c_str(),(int)s.size(),&r,DT_NOPREFIX|(a==WRAP?DT_WORDBREAK:DT_SINGLELINE|DT_VCENTER|(w?DT_END_ELLIPSIS:0))|(a==CENTER?DT_CENTER:a==RIGHT?DT_RIGHT:DT_LEFT));return textWidth(s,f,size);}

static gp::Bitmap*resource(const char*name){static std::map<string,gp::Bitmap*> all;auto&b=all[name];if(b)return b;HRSRC h=FindResourceA(nullptr,name,(LPCSTR)RT_RCDATA);if(!h)return nullptr;DWORD n=SizeofResource(nullptr,h);HGLOBAL m=GlobalAlloc(GMEM_MOVEABLE,n);memcpy(GlobalLock(m),LockResource(LoadResource(nullptr,h)),n);GlobalUnlock(m);IStream*s=nullptr;CreateStreamOnHGlobal(m,TRUE,&s);b=gp::Bitmap::FromStream(s);return b;}
// A picture in the size of this screen. Made once, because a good reduction takes a while.
static gp::Bitmap*picture(const char*name,double size){static std::map<std::pair<string,int>,gp::Bitmap*> all;int n=(int)std::lround(size*S);auto&b=all[{name,n}];if(b)return b;gp::Bitmap*o=resource(name);if(!o)return nullptr;b=new gp::Bitmap(n,n,PixelFormat32bppPARGB);gp::Graphics g(b);g.SetInterpolationMode(gp::InterpolationModeHighQualityBicubic);g.SetPixelOffsetMode(gp::PixelOffsetModeHighQuality);gp::ImageAttributes a;a.SetWrapMode(gp::WrapModeTileFlipXY);g.DrawImage(o,gp::Rect(0,0,n,n),0,0,o->GetWidth(),o->GetHeight(),gp::UnitPixel,&a);return b;}
static void place(gp::Graphics&g,const char*name,double x,double y,double size,double fade=1){auto*b=picture(name,size);if(!b)return;INT X=(INT)std::lround((x+ox)*S),Y=(INT)std::lround((y+oy)*S),w=b->GetWidth(),h=b->GetHeight();if(fade>=1){g.DrawImage(b,X,Y,w,h);return;}
  gp::ColorMatrix m={{{1,0,0,0,0},{0,1,0,0,0},{0,0,1,0,0},{0,0,0,(float)fade,0},{0,0,0,0,1}}};gp::ImageAttributes a;a.SetColorMatrix(&m);g.DrawImage(b,gp::Rect(X,Y,w,h),0,0,w,h,gp::UnitPixel,&a);}

// ---- the danger zones, straight from raid-visuals-assets.mpq or a test file

static HANDLE assets=nullptr;static std::map<string,HANDLE> packFiles;static vector<Pack> packs;
static vector<char> readFrom(HANDLE a,const string&n){vector<char> d;HANDLE q;if(!a||!SFileOpenFileEx(a,n.c_str(),0,&q))return d;DWORD s=SFileGetFileSize(q,nullptr),r=0;if(s<64u<<20){d.resize(s);if(!SFileReadFile(q,d.data(),s,&r,nullptr)||r!=s)d.clear();}SFileCloseFile(q);return d;}
// a zone: the name of a warning, or "test file|model"
static HANDLE packOf(const string&id){size_t k=id.find('|');if(k==string::npos)return nullptr;auto i=packFiles.find(id.substr(0,k));return i==packFiles.end()?nullptr:i->second;}
static std::map<string,std::unique_ptr<Zone>>&zones(){static std::map<string,std::unique_ptr<Zone>> all;return all;}
static Zone*zone(const string&id,bool moving=true){auto&z=zones()[id+(moving?"":"*")];if(z)return*z?z.get():nullptr;z=std::make_unique<Zone>();HANDLE own=packOf(id);const Warning*w=findWarning(id);string m=own?id.substr(id.find('|')+1):w?w->model:"Spells\\Alarm.m2";
  vector<char> d;if(!own&&!moving)d=readFrom(assets,"Still\\"+m);if(d.empty())d=readFrom(own?own:assets,m);
  z->load(d,[&](const string&n){string b=n.substr(n.rfind('\\')==string::npos?0:n.rfind('\\')+1);for(HANDLE a:{own,assets})for(const char*k:{"Spells1024\\","Spells\\"}){auto x=readFrom(a,k+b);if(!x.empty())return x;}auto x=readFrom(own?own:assets,n);return x;});return*z?z.get():nullptr;}
static float again(const string&id){auto*w=findWarning(id);return w?w->round:20.f;}
static double now(){return GetTickCount64()/1000.;}
static bool lies(const string&id){auto*w=findWarning(id);return w&&w->lies;}
// Draws a zone so that all of it fits in the box. Returns where the boss stands.
static std::pair<double,double> drawZone(uint32_t*px,int stride,Box b,const string&id,double t,bool moving,double fade=1){int X=(int)std::lround((b.x+ox)*S),Y=(int)std::lround((b.y+oy)*S),w=(int)std::lround(b.w*S),h=(int)std::lround(b.h*S);if(X<0||Y<0||X+w>page.w||Y+h>page.h)return{-1,-1};Zone*z=zone(id,moving);if(!z)return{-1,-1};
  bool lie=lies(id);float along=z->front+z->back,across=z->left+z->right,s=std::min((lie?w:h)/along,(lie?h:w)/across)*.985f,cx=(z->front-z->back)/2,cy=(z->left-z->right)/2;GdiFlush();z->draw(px+size_t(Y)*stride+X,stride,w,h,(float)t,s,cx,cy,lie,(float)fade);
  return lie?std::make_pair(b.x+b.w/2-cx*s/S,b.y+b.h/2+cy*s/S):std::make_pair(b.x+b.w/2+cy*s/S,b.y+b.h/2+cx*s/S);}

// ---- what you can click, and what moves

struct Hot{Box b;string id;function<void()> go;double round;bool drag;};
static vector<Hot> hots;static string focus,hover;static bool keys=false;                  // keys: you use the keyboard, so show where you are
struct Moving{Box b;function<void(Canvas&,gp::Graphics&)> draw;};static vector<Moving> movers;
static Box clip{0,0,W,H};
static bool hot(Box b,const string&id,function<void()> go,double q=6){b.x+=ox;b.y+=oy;double y0=std::max(b.y,clip.y),y1=std::min(b.y+b.h,clip.y+clip.h);if(y1-y0<2)return false;hots.push_back({{b.x,y0,b.w,y1-y0},id,std::move(go),q,false});return hover==id;}
static void redraw(){if(win)InvalidateRect(win,nullptr,FALSE);}

struct Item{wstring text,note;bool on;function<void()> pick;string zone;};
struct Popup{bool open=false;Box from;wstring title;vector<Item> items;double scroll=0;string id;}pop;
struct Ask{bool open=false;wstring title,text,yes;function<void()> go;}ask;
struct List{double scroll=0,full=0;Box b{};}list;

static void button(Box b,const string&id,const wstring&t,const wstring&sub,function<void()> go,bool wait=false){bool h=!wait&&hot(b,id,go,8);fill(b,wait?0x24483F:h?0xF3D288:GOLD,8);Col c=wait?0xB9CCC1:INK;if(sub.empty())write(b.x,b.y+b.h/2-13,t,BOLD,19,c,b.w,CENTER);else{write(b.x+26,b.y+8,t,BOLD,19,c);write(b.x+26,b.y+32,sub,PLAIN,15,c,b.w-30);}}
static double link(double x,double y,const string&id,const wstring&t,function<void()> go,Col c=TEXT,double size=17,Face f=MEDIUM){double w=textWidth(t,f,size);bool h=go?hot({x-4,y-6,w+8,size*1.36+12},id,go):false;write(x,y,t,f,size,h?GOLD:c);if(go)fill({x,y+size*1.36,w,1},h?GOLD:c,0,170);return w;}
static void toggle(double x,double y,const string&id,bool on,function<void()> go,bool small=false){double w=small?44:52,h=small?24:28,k=small?14:18;bool o=hot({x-4,y-8,w+8,h+16},id,go,h/2+6);fill({x,y,w,h},on?GOLD:BAR,h/2);frame({x,y,w,h},on?GOLD:o?SOFT:EDGE,h/2);fill({on?x+w-k-5:x+5,y+(h-k)/2,k,k},on?BAR:0xB9CCC1,k/2);}
static void ringButton(double x,double y,const string&id,bool left,function<void()> go){bool h=hot({x,y,44,44},id,go,22);frame({x,y,44,44},h?GOLD:EDGE,22);gp::Pen p(C(h?GOLD:TEXT),float(2*S));p.SetStartCap(gp::LineCapRound);p.SetEndCap(gp::LineCapRound);p.SetLineJoin(gp::LineJoinRound);double d=left?-1:1;gp::PointF q[3]={{float((x+22-3*d)*S),float((y+16)*S)},{float((x+22+3*d)*S),float((y+22)*S)},{float((x+22-3*d)*S),float((y+28)*S)}};G->DrawLines(&p,q,3);}
static void arrow(double x,double y,bool up,Col c){gp::Pen p(C(c),float(2*S));p.SetStartCap(gp::LineCapRound);p.SetEndCap(gp::LineCapRound);double d=up?1:-1;gp::PointF q[3]={{float((x-5+ox)*S),float((y+2.5*d+oy)*S)},{float((x+ox)*S),float((y-2.5*d+oy)*S)},{float((x+5+ox)*S),float((y+2.5*d+oy)*S)}};G->DrawLines(&p,q,3);}
// A zone in the page. When it moves, only that part of the window is drawn again.
static void showZone(Box b,const string&id,bool moving,bool dot,double pose=-1,double fade=1){b.x+=ox;b.y+=oy;bool alive=moving&&pose<0;const Warning*w=findWarning(id);double t=pose>=0?pose:w&&!w->moves?1:0;double ax=ox,ay=oy;ox=oy=0;
  auto one=[=](Canvas&c,gp::Graphics&g){auto q=drawZone(c.px,c.w,b,id,alive?std::fmod(now(),again(id)):t,moving,fade);if(dot&&q.first>=0){gp::SolidBrush in(C(0x101814));gp::Pen p(C(0xFFFFFF),float(2.4*S));gp::RectF r(float((q.first-6)*S),float((q.second-6)*S),float(12*S),float(12*S));g.FillEllipse(&in,r);g.DrawEllipse(&p,r);}};
  if(alive&&(packOf(id)||(w&&w->moves)))movers.push_back({b,one});else one(page,*G);ox=ax;oy=ay;}
static double pose(const string&id){auto*w=findWarning(id);return w?w->pose:1;}

// ---- the turtle in its circle

static double TX=6,TY=104;static int stepNow=0;static double blinkAt=3;
static void ring(gp::Graphics&g,const string&state,double part){const double k=344/324.;struct P{Col a,b;};static const std::map<string,P> all={{"ready",{0xCF4A1E,0xFFB878}},{"old",{0x5C4630,0xA98558}},{"dark",{0xE0621E,0xFFD27A}},{"done",{0xD9A03C,0xFFF0B8}},{"problem",{0xA81C2A,0xFF7C86}},{"test",{0x4A6BC4,0xB9D0FF}}};P c=all.at(state);
  auto at=[&](double t,double m){double r=t*3.14159265/180;return gp::PointF(float((TX+(160+154*m*std::sin(r))*k)*S),float((TY+(262-48*m*std::cos(r))*k)*S));};gp::RectF box(at(270,1).X,at(0,1).Y,at(90,1).X-at(270,1).X,at(180,1).Y-at(0,1).Y);
  gp::SolidBrush in(C(c.a,51));g.FillEllipse(&in,box);auto pen=[&](Col q,double w,int a){return gp::Pen(C(q,a),float(w*k*S));};{auto p=pen(0x04110F,13,140);g.DrawEllipse(&p,box);}if(state=="dark"){auto p=pen(0x5A3420,5,255);g.DrawEllipse(&p,box);}
  vector<gp::PointF> v;for(double t=0;t<=360*part+.01;t+=2)v.push_back(at(t,1));if(part<1&&part>0)v.push_back(at(360*part,1));
  for(auto q:{std::make_tuple(c.a,15.,89),std::make_tuple(c.a,8.,255),std::make_tuple(c.b,3.,255)}){auto p=pen(std::get<0>(q),std::get<1>(q),std::get<2>(q));p.SetLineJoin(gp::LineJoinRound);if(state=="old"){float w=float(std::get<1>(q)),d[2]={20/w,15/w};p.SetDashPattern(d,2);}if(v.size()>1){if(part>=1)g.DrawPolygon(&p,v.data(),(INT)v.size()-1);else g.DrawLines(&p,v.data(),(INT)v.size());}}
  for(double t:{90.,270.,127.,233.}){gp::PointF q[3]={at(t-6,.8),at(t,.9),at(t+6,.8)};auto p=pen(c.b,5,230);p.SetStartCap(gp::LineCapRound);p.SetEndCap(gp::LineCapRound);p.SetLineJoin(gp::LineJoinRound);g.DrawLines(&p,q,3);}
  if(state=="dark"){auto o=at(360*part,1);for(double r:{19.,14.,10.}){float z=float(r*k*S);gp::SolidBrush b(C(0xFFD98A,60));g.FillEllipse(&b,gp::RectF(o.X-z,o.Y-z,2*z,2*z));}float z=float(6*k*S);gp::SolidBrush b(C(0xFFF8E2));g.FillEllipse(&b,gp::RectF(o.X-z,o.Y-z,2*z,2*z));}}
static double shown=0;                                         // the progress glides to the step it is at
static void turtle(const string&state){ox=oy=0;Box b{TX,TY,344,344};
  if(state=="working"){movers.push_back({{0,TY-2,356,350},[](Canvas&,gp::Graphics&g){double to=stepNow/13.;shown+=(to-shown)*.12;if(to-shown<.002)shown=to;ring(g,"dark",shown);place(g,"dark",TX,TY,344);int n=(int)(shown*13+.35);if(n>0){const float k=float(344/324.*S);gp::GraphicsPath p;p.SetFillMode(gp::FillModeWinding);for(int i=0;i<n&&i<(int)PLATES.size();i++){vector<gp::PointF> v;for(auto&q:PLATES[i])v.push_back({float(TX*S)+q.first*k,float(TY*S)+(q.second+4)*k});p.StartFigure();p.AddPolygon(v.data(),(INT)v.size());}g.SetClip(&p);place(g,"gold",TX,TY,344);g.ResetClip();}}});return;}
  ring(*G,state,1);place(*G,state.c_str(),TX,TY,344);
  if(state!="old"&&state!="done")movers.push_back({{TX+90,TY+200,160,70},[](Canvas&,gp::Graphics&g){double t=now();if(t>blinkAt+.13)blinkAt=t+2.5+std::fmod(t*7.31,4);if(t>=blinkAt)place(g,"lids",TX,TY,344);}});(void)b;}

// ---- the pages

static string where="home",problem;static int raid=0,row=0,taps=0;static vector<wstring> facts;static ULONGLONG startedAt=0;constexpr ULONGLONG STARTING=25000;static bool started=false,copied=false,testRun=false;
static std::atomic<bool> busy{false};static std::thread worker;
static void go(const string&p){ask.open=false;where=p;if(p=="home")lookAtGame();pop.open=false;list.scroll=0;taps=0;copied=false;focus.clear();redraw();}
enum Net{QUIET,LOADING,NEWER,PROGRAM,NEWEST,FAILED};static std::atomic<int> net{QUIET},percent{0};static Online found;static std::thread web;static string netText;
static void lookForUpdate(bool asked);static void getUpdate();static void getTests();
static void patch(bool test);static void play();static bool undoing=false,patchNext=false,offline=false,tookOut=false;static bool nothing(){return !st.danger&&!st.birds;}static void undo();static void addTestFile(const fs::path&);
static void openWeb(const wstring&u){ShellExecuteW(win,L"open",u.c_str(),nullptr,nullptr,SW_SHOWNORMAL);}

static wstring choose(bool folder){wstring out;IFileOpenDialog*d=nullptr;if(FAILED(CoCreateInstance(CLSID_FileOpenDialog,nullptr,CLSCTX_ALL,IID_PPV_ARGS(&d))))return out;DWORD o=0;d->GetOptions(&o);d->SetOptions(o|FOS_FORCEFILESYSTEM|(folder?FOS_PICKFOLDERS:0));
  if(!folder){COMDLG_FILTERSPEC f[1]={where=="tester"?COMDLG_FILTERSPEC{L"Test file",L"*.mpq"}:COMDLG_FILTERSPEC{L"Program",L"*.exe"}};d->SetFileTypes(1,f);}fs::path r=root();if(!r.empty()&&where!="tester"){IShellItem*i=nullptr;if(SUCCEEDED(SHCreateItemFromParsingName(r.wstring().c_str(),nullptr,IID_PPV_ARGS(&i)))){d->SetFolder(i);i->Release();}}
  if(SUCCEEDED(d->Show(win))){IShellItem*i=nullptr;if(SUCCEEDED(d->GetResult(&i))){PWSTR p=nullptr;if(SUCCEEDED(i->GetDisplayName(SIGDN_FILESYSPATH,&p))){out=p;CoTaskMemFree(p);}i->Release();}}d->Release();return out;}

static wstring nameOf(const string&id){if(id=="alarm")return T("Red cross","红叉");for(auto&r:raids())for(auto&x:r.rows)if(id==x.id)return T(x.boss)+T(": ","：")+T(x.spell);for(auto&p:packs)for(auto&d:p.designs)if(id==p.file.filename().string()+"|"+d.model)return T("New: ","新：")+wide(d.name);return id.empty()?T("Nothing","无"):wide(id);}

static bool sub(){return !busy&&!patchNext&&(where=="pick"||where=="mounts"||where=="tester");}
static void titleBar(){if(sub()){bool h=hot({14,6,40+textWidth(T("Back","返回"),MEDIUM,17),36},"up",[]{go("home");},8);gp::Pen p(C(h?GOLD:TEXT),float(2*S));p.SetStartCap(gp::LineCapRound);p.SetEndCap(gp::LineCapRound);p.SetLineJoin(gp::LineJoinRound);gp::PointF q[3]={{float(30*S),float(18*S)},{float(24*S),float(24*S)},{float(30*S),float(30*S)}};G->DrawLines(&p,q,3);write(38,12,T("Back","返回"),MEDIUM,17,h?GOLD:TEXT);}
  else{bool z=st.chinese;st.chinese=false;write(24,14,L"Raid Visuals Rebuild",PLAIN,15,SOFT);st.chinese=z;}
  if(!busy&&!patchNext){bool a=hot({630,8,56,30},"english",[]{st.chinese=false;saveState();redraw();}),b=hot({692,8,74,30},"chinese",[]{st.chinese=true;saveState();redraw();});bool z=st.chinese;st.chinese=false;write(638,14,L"English",MEDIUM,15,!z||a?GOLD:SOFT);st.chinese=true;write(702,13,L"简体中文",PLAIN,15.5,z||b?GOLD:SOFT);st.chinese=z;fill({692,16,1,15},EDGE);}
  Col c=SOFT;{bool h=hot({788,4,40,40},"minimize",[]{ShowWindow(win,SW_MINIMIZE);});gp::Pen p(C(h?GOLD:c),float(1.8*S));G->DrawLine(&p,float(802*S),float(23*S),float(814*S),float(23*S));}
  {bool h=hot({832,4,40,40},"close",[]{PostMessageW(win,WM_CLOSE,0,0);});gp::Pen p(C(h?GOLD:c),float(1.8*S));G->DrawLine(&p,float(847*S),float(18*S),float(857*S),float(28*S));G->DrawLine(&p,float(857*S),float(18*S),float(847*S),float(28*S));}}
static double footWide=0;
static void footer(){fill({0,508,W,52},BAR);footWide=write(24,522,T("Version ","版本 ")+wide(graphics)+(sharp?T(", sharp pictures","，高清图片"):L""),PLAIN,16,SOFT);}
static void heading(const wstring&a,const wstring&b){write(364,52,a,HEADING,36,HEAD,490);write(364,106,b,PLAIN,17,SOFT,490,textWidth(b,PLAIN,17)>488?WRAP:LEFT);}
static void factLines(double y){for(auto&f:facts){line(364,y,472);write(364,y+13,f,PLAIN,17,TEXT,472);y+=51;}if(!facts.empty())line(364,y,472);}

static void openLoaders(){pop=Popup();pop.open=true;pop.id="loader";pop.from={364,424,372,62};pop.title=T("Start the game with","启动程序");string now=loader();for(auto&f:loaders())pop.items.push_back({fileName(f),low(f)=="wow.exe"?T("Original","原版"):T("Found","已找到"),f==now,[f]{st.loader=f;saveState();}});
  pop.items.push_back({T("Choose another program","选择其他程序"),L"*",false,[]{wstring p=choose(false);if(p.empty())return;std::error_code ec;fs::path q(p),r=root();st.loader=fs::equivalent(q.parent_path(),r,ec)?q.filename().string():q.string();saveState();redraw();}});}
static void updateLine(){wstring t;function<void()> f;Col c=SOFT;string v=found.version;switch(net){case LOADING:t=percent?T("Downloading ","正在下载 ")+std::to_wstring(percent)+L"%":T("Looking for updates...","正在检查更新…");break;case NEWER:t=T("Get version ","获取版本 ")+wide(v);f=getUpdate;c=GOLD;break;case PROGRAM:t=T("Version ","版本 ")+wide(v)+T(" is out. Open the page"," 已发布，打开页面");f=[]{openWeb(wstring(GITHUB)+L"/releases/latest");};c=GOLD;break;case NEWEST:t=T("You have the newest version","已是最新版本");break;case FAILED:t=T("No update: ","无法更新：")+wide(netText);f=[]{lookForUpdate(true);};break;default:t=T("Check for updates","检查更新");f=[]{lookForUpdate(true);};}
  link(W-24-textWidth(t,PLAIN,16),522,"updates",t,f,c,16,PLAIN);}
static void homePage(){
  bool newOne=net==NEWER&&!nothing(),exit=nothing()&&(fresh||st.choices=="undone")&&!st.tested,out=nothing()&&!exit&&dirty(),old=!fresh&&!current,want=!exit&&(fresh||old||dirty()||st.tested||newOne);string state=old||st.tested||(newOne&&!exit)?"old":"ready";turtle(state);hot({40,120,280,320},"turtle",[]{if(++taps>=5){packs.clear();go("tester");}},20);
  if(st.tested)heading(T("Your test patch is on","测试补丁已启用"),T("Patch again before you raid.","团队副本前请重新安装补丁。"));else if(exit)heading(T("Nothing is turned on","没有启用任何内容"),T("Turn on what you want in your game.","请启用你想要的内容。"));else if(out)heading(T("Both are off now","两项均已关闭"),T("They are still in your game. One more patch takes them out.","它们仍在游戏中，再安装一次补丁即可移除。"));
  else if(newOne)heading(T("New visuals are out","新效果已发布"),T("Version ","版本 ")+wide(found.version)+T(" is on GitHub. You get it when you patch."," 已在 GitHub 上发布，安装补丁时会自动获取。"));else if(fresh)heading(T("Ready when you are","准备就绪"),T("Patch your game once. After that, you only press Play.","先安装一次补丁，之后只需点击开始。"));
  else if(!st.with.empty()&&st.with!=graphics)heading(T("New visuals are ready","新效果已就绪"),T("Patch your game to use version ","重新安装补丁以使用版本 ")+wide(graphics)+T(".","。"));
  else if(st.choices=="undone")heading(T("Your old patch is on","正在使用旧补丁"),T("Patch again to get your visuals back.","重新安装补丁即可恢复效果。"));
  else if(old)heading(T("Your patch is out of date","补丁已过期"),T("Your game has other files now. Patch again to see everything.","游戏文件已改变，请重新安装补丁。"));else if(dirty())heading(T("Your choices have changed","你的选择已改变"),T("Patch your game to use them.","重新安装补丁后生效。"));else heading(T("All good, go play","一切就绪，开始吧"),T("Your patch fits the game. Nothing to do.","补丁与游戏匹配，无需操作。"));
  double y=151;line(364,y,472);showZone({369,y+16,62,62},"bomb",st.moving,false,st.moving?-1:3.2,st.danger?1:.3);write(454,y+22,T("Danger zones","危险区域"),BOLD,18,TEXT);double w=write(454,y+47,T("See where boss spells hit.","显示首领技能的命中范围。"),PLAIN,16,SOFT);link(454+w+6,y+47,"see",T("See and choose","查看和选择"),[]{go("pick");},GOLD,16,PLAIN);toggle(782,y+32,"danger",st.danger,[]{st.danger=!st.danger;saveState();redraw();});
  y=244;line(364,y,472);place(*G,"chicken",369,y+16,62,st.birds?1:.4);write(454,y+22,T("Chicken mounts","小鸡坐骑"),BOLD,18,TEXT);w=write(454,y+47,T("Only you see them.","只有你自己能看到。"),PLAIN,16,SOFT);link(454+w+6,y+47,"mounts",T("Choose mounts","选择坐骑"),[]{readMounts();go("mounts");},GOLD,16,PLAIN);toggle(782,y+32,"birds",st.birds,[]{st.birds=!st.birds;saveState();redraw();});line(364,337,472);
  string l=loader();wstring sub=l.empty()?T("no WoW.exe found","未找到 WoW.exe"):T("with ","使用 ")+fileName(l);
  bool look=want&&st.danger&&(newOne||st.seen!=graphics);wstring name=exit?T("Exit","退出"):out?T("Take them out","移除"):newOne?T("Update your game","更新游戏"):look?T("Patch your game","安装补丁"):want?T("Patch and play","安装补丁并开始"):T("Play","开始游戏");if(look)sub=T("then have a look","然后查看效果");if(exit)sub=T("nothing to patch","无需安装补丁");if(out)sub=T("the HD fixes stay","保留高清修复");
  bool a=hot({364,424,196,62},"main",[want,exit]{if(exit)PostMessageW(win,WM_CLOSE,0,0);else if(want)patch(false);else play();},8),h=!exit&&hot({561,424,47,62},"loader",openLoaders,8);double bw=exit?196:244;fill({364,424,bw,62},GOLD,8);if(a||h){G->SetClip(R(a?Box{364,424,196.5,62}:Box{560.5,424,47.5,62}));fill({364,424,bw,62},0xF3D288,8);G->ResetClip();}if(!exit){fill({560,424,1,62},0xB08C3C);arrow(584,455,true,INK);}write(390,432,name,BOLD,19,INK);write(390,456,sub,PLAIN,15,INK,166);
  if(exit)link(584,443,"second",T("Patch the HD fixes only","仅安装高清修复"),[]{patch(false);});else if(want&&!fresh)link(632,443,"second",T("Play without patching","不安装补丁直接开始"),play);else if(!fresh&&backup&&!st.undone)link(632,443,"second",T("Undo last patch","撤销上次补丁"),undo);
  footer();if(want&&!fresh&&backup&&!st.undone)link(24+footWide+26,522,"undo",T("Undo last patch","撤销上次补丁"),undo,SOFT,16,PLAIN);updateLine();}
static void workingPage(){turtle("working");if(patchNext)heading(T("Getting the newest visuals","正在获取最新效果"),percent?T("Downloading version ","正在下载版本 ")+wide(found.version)+L": "+std::to_wstring(percent)+L"%":T("Looking on GitHub...","正在检查 GitHub…"));else heading(undoing?T("Putting your old patch back","正在恢复旧补丁"):testRun?T("Making a test patch","正在制作测试补丁"):T("Patching your game","正在安装补丁"),undoing?wstring():T("Step ","第 ")+std::to_wstring(std::max(1,stepNow))+(stepNow<10?T(" of 13: reading the lists of your game"," / 13 步：读取游戏列表"):stepNow<13?T(" of 13: checking your HD mods"," / 13 步：检查高清模组"):T(" of 13: packing your new patch"," / 13 步：打包新补丁")));button({364,424,196,62},"wait",T("Please wait","请稍候"),L"",nullptr,true);footer();}
static wstring undoneText(){static const char*en[]={"January","February","March","April","May","June","July","August","September","October","November","December"};string&n=outcome.undone;int y,m,d,t;if(sscanf(n.c_str(),"patch-O %d-%d-%d %d",&y,&m,&d,&t)!=4||m<1||m>12)return T("There was no older patch, so you have none now.","没有更早的补丁，现在未安装任何补丁。");char b[96],z[96];snprintf(b,96,"It is the one you had until %d %s, %02d:%02d.",d,en[m-1],t/10000,t/100%100);snprintf(z,96,"这是你在 %d 月 %d 日 %02d:%02d 之前使用的补丁。",m,d,t/10000,t/100%100);return T(b,z);}
static void donePage(){turtle("done");heading(started?T("Good luck in there!","祝你好运！"):problem=="undo"?T("Your old patch is back","旧补丁已恢复"):testRun?T("Your test patch is ready","测试补丁已就绪"):tookOut?T("They are out","已移除"):T("Done. Have a look","完成，来看看吧"),started?T("Starting ","正在启动 ")+fileName(loader())+T(". This window closes by itself.","。此窗口会自动关闭。"):problem=="undo"?undoneText():testRun?T("Forgot one? Point at the spell in the game. Patch again before you raid.","忘记了？在游戏中将鼠标指向该法术即可。团队副本前请重新安装补丁。"):tookOut?T("No danger zones and no chickens. Only the fixes for your HD mods stay.","没有危险区域，也没有小鸡。仅保留高清模组的修复。"):T("These are your visuals. Click one to see it large.","这些是你的效果，点击可放大查看。"));
  factLines(155);double y=155+51*facts.size()+16;if(problem!="undo"&&!testRun&&st.danger){double x=364;int shown_=0;for(auto&d:visuals().zones){const string&id=d.id;if(!d.done||st.off.count(id)||shown_==7)continue;shown_++;bool h=hot({x,y,58,58},"strip"+id,[id]{for(size_t r=0;r<raids().size();r++)for(size_t i=0;i<raids()[r].rows.size();i++)if(raids()[r].rows[i].id==id){go("pick");raid=(int)r;row=(int)i;return;}});if(h)fill({x-3,y-3,64,64},PANEL,8);showZone({x,y,58,58},id,st.moving,false,pose(id));x+=69;}}
  if(started&&GetTickCount64()-startedAt<STARTING)button({364,424,204,62},"wait",T("Starting...","正在启动…"),L"",nullptr,true);else if(started)button({364,424,204,62},"main",T("Back to the patcher","返回"),L"",[]{go("home");});else{string l=loader();button({364,424,204,62},"main",T("Play","开始游戏"),l.empty()?L"":T("with ","使用 ")+fileName(l),play);}
  double at=592;auto also=[&](const char*id,const wstring&t,function<void()> f){at+=link(at,443,id,t,f)+26;};
  if(!testRun&&problem!="undo"&&st.danger)also("second",T("See your visuals","查看你的效果"),[]{go("pick");});else if(!started){also("second",T("Back to the patcher","返回"),[]{go("home");});if(problem=="undo"&&backup)also("more",T("Undo one more","再撤销一次"),undo);}
  if(!started)also("exit",T("Exit","退出"),[]{PostMessageW(win,WM_CLOSE,0,0);});footer();}
static void copyLog(){string s;{std::ifstream f(home/"rebuild-log.txt",std::ios::binary);s=string((std::istreambuf_iterator<char>(f)),{});}wstring w=wide(s);if(!OpenClipboard(win))return;EmptyClipboard();HGLOBAL m=GlobalAlloc(GMEM_MOVEABLE,(w.size()+1)*2);memcpy(GlobalLock(m),w.c_str(),(w.size()+1)*2);GlobalUnlock(m);SetClipboardData(CF_UNICODETEXT,m);CloseClipboard();copied=true;redraw();}
static void problemPage(){turtle("problem");bool use=problem.find("lose the game")!=string::npos;heading(use?T("The patch is in use","补丁正在被使用"):T("Something went wrong","出现问题"),use?T("The game is probably still open. Close it and try again.","游戏可能仍在运行。请关闭游戏后重试。"):wide(problem));facts={T("Nothing has changed. Your old patch still works.","没有任何改动，旧补丁仍然有效。"),T("Still stuck? Copy the log and paste it on Discord.","仍有问题？复制日志并发到 Discord。")};factLines(195);
  button({364,424,196,62},"main",T("Try again","重试"),L"",[]{patch(testRun);});double w=link(584,443,"second",copied?T("Copied","已复制"):T("Copy log","复制日志"),copyLog);link(584+w+28,443,"third",T("Back","返回"),[]{go("home");});footer();}
static void findPage(){turtle("old");heading(T("Where is your game?","游戏在哪里？"),T("Choose the folder of World of Warcraft 1.12.1, with WoW.exe in it. Newer versions do not work.","请选择魔兽世界 1.12.1 的文件夹（包含 WoW.exe）。不支持更新的版本。"));button({364,424,232,62},"main",T("Choose the folder","选择文件夹"),L"",[]{wstring p=choose(true);if(p.empty())return;if(findData(p).empty()){facts={T("There is no 1.12.1 game in that folder.","该文件夹中没有 1.12.1 游戏。")};redraw();return;}facts.clear();st.game=p;saveState();lookAtGame();go("home");});factLines(190);footer();}

// a list you can scroll
static void beginList(Box b,double full){list.b=b;list.full=full;list.scroll=std::max(0.,std::min(list.scroll,full-b.h));clip=b;auto r=R(b);G->SetClip(r);IntersectClipRect(page.dc,(int)r.X,(int)r.Y,(int)r.GetRight(),(int)r.GetBottom());oy=b.y-list.scroll;ox=b.x;}
static void endList(){ox=oy=0;G->Flush(gp::FlushIntentionSync);G->ResetClip();SelectClipRgn(page.dc,nullptr);Box b=list.b;clip={0,0,W,H};if(list.full>b.h+1){double h=std::max(40.,b.h*b.h/list.full),y=b.y+(b.h-h)*list.scroll/(list.full-b.h);fill({b.x+b.w-5,y,5,h},hover=="bar"?SOFT:EDGE,2.5);hots.push_back({{b.x+b.w-12,b.y,16,b.h},"bar",nullptr,4,true});}}
static bool seen(double y,double h){return y+h>list.scroll&&y<list.scroll+list.b.h;}
static void step(int d){int n=0,at=0;for(size_t r=0;r<raids().size();r++)for(size_t i=0;i<raids()[r].rows.size();i++,n++)if((int)r==raid&&(int)i==row)at=n;at=(at+d+n)%n;n=0;for(size_t r=0;r<raids().size();r++)for(size_t i=0;i<raids()[r].rows.size();i++,n++)if(n==at){raid=(int)r;row=(int)i;}double y=60.*row;if(y<list.scroll)list.scroll=y;if(y+60>list.scroll+list.b.h)list.scroll=y+60-list.b.h;redraw();}
static bool needsPatch(){return fresh||!current||dirty()||st.tested;}
// Your choices count after a patch. So this says if they are in the game already, or puts them there.
static void patchButton(){if(needsPatch()){if(nothing()){write(W-224,518,T("Danger zones are off","危险区域已关闭"),PLAIN,16,WARN,200,RIGHT);return;}bool look=st.danger&&(net==NEWER||st.seen!=graphics);button({W-172,505,148,46},"main",look?T("Patch your game","安装补丁"):T("Patch and play","安装补丁并开始"),L"",[]{patch(false);});}else write(W-224,518,T("In your game","已安装"),PLAIN,16,SOFT,200,RIGHT);}
static void pickPage(){auto&R0=raids()[raid];auto&c=R0.rows[row];const Warning*w=findWarning(c.id);string id=c.id;
  showZone({24,54,340,340},id,st.moving,w->dot);if(w->cross)movers.push_back({{24,54,340,340},[id,both=w->moves&&st.moving](Canvas&c,gp::Graphics&){if(both)drawZone(c.px,c.w,{24,54,340,340},id,std::fmod(now(),again(id)),true);double t=std::fmod(now(),2.4),f=t<.12?t/.12:t<.75?1:t<1.1?(1.1-t)/.35:0;Zone*z=zone(id),*x=zone("alarm");if(f>0&&z&&x){int w=(int)std::lround(340*S),X=(int)std::lround(24*S),Y=(int)std::lround(54*S);GdiFlush();x->draw(c.px+size_t(Y)*c.w+X,c.w,w,w,1,w/std::max(z->front+z->back,z->left+z->right)*.985f,0,0,false,(float)f);}}});
  ringButton(24,424,"back",true,[]{step(-1);});ringButton(320,424,"next",false,[]{step(1);});wstring t=T(c.text);bool two=textWidth(t,PLAIN,17)>236;{G->Flush(gp::FlushIntentionSync);SelectObject(page.dc,font(PLAIN,17));SetTextColor(page.dc,RGB(TEXT>>16,TEXT>>8&255,TEXT&255));RECT r{(LONG)(76*S),(LONG)((two?406:422)*S),(LONG)(312*S),(LONG)(470*S)};DrawTextW(page.dc,t.c_str(),-1,&r,DT_CENTER|DT_WORDBREAK|DT_NOPREFIX);}
  int n=0,at=0;for(size_t r=0;r<raids().size();r++)for(size_t i=0;i<raids()[r].rows.size();i++){n++;if((int)r==raid&&(int)i==row)at=n;}write(76,two?458:447,std::to_wstring(at)+T(" of "," / ")+std::to_wstring(n),PLAIN,15,SOFT,236,CENTER);
  write(392,46,T("Your visuals","你的效果"),HEADING,32,HEAD);double x=392;for(size_t i=0;i<raids().size();i++){wstring s=T(raids()[i].name);double k=textWidth(s,MEDIUM,17)+22;bool h=hot({x,92,k,43},"raid"+std::to_string(i),[i]{raid=(int)i;row=0;list.scroll=0;redraw();});write(x,102,s,MEDIUM,17,(int)i==raid?HEAD:h?TEXT:SOFT,k,CENTER);if((int)i==raid)fill({x,133,k,3},GOLD);x+=k;}line(392,136,464);
  double rh=60;beginList({392,137,470,359},rh*R0.rows.size());for(size_t i=0;i<R0.rows.size();i++){double y=rh*i;if(!seen(y,rh))continue;auto&q=R0.rows[i];string k=q.id;bool on=!st.off.count(k),h=hot({0,y,396,rh-1},"row"+std::to_string(i),[i]{row=(int)i;redraw();},4);if((int)i==row)fill({0,y,455,rh-1},PANEL);else if(h)fill({0,y,455,rh-1},PANEL,0,120);
    {Box b{8,y+7,46,46};double top=b.y+oy,bot=top+46;if(top>=list.b.y&&bot<=list.b.y+list.b.h)showZone(b,k,st.moving,false,pose(k));if(!on)fill({6,y+5,50,50},BG,0,170);}write(68,y+7,T(q.boss),BOLD,17.5,on?TEXT:SOFT,320);write(68,y+30,T(q.spell),PLAIN,16,SOFT,320);toggle(404,y+18,"off"+std::to_string(i),on,[k]{if(!st.off.erase(k))st.off.insert(k);saveState();redraw();},true);fill({0,y+rh-1,455,1},LINE);}endList();
  if(!R0.about.en.empty()){wstring t=T(R0.about);double y=137+rh*R0.rows.size()+18;fill({392,y,455,496-y-14},PANEL,8,150);G->Flush(gp::FlushIntentionSync);bool first=true;y+=14;for(size_t p=0;p<=t.size();){size_t q=t.find(L'|',p);if(q==wstring::npos)q=t.size();wstring x=t.substr(p,q-p);p=q+1;Face f=first?BOLD:PLAIN;double z=first?17:16;SelectObject(page.dc,font(f,z));SetTextColor(page.dc,RGB((first?HEAD:TEXT)>>16,(first?HEAD:TEXT)>>8&255,(first?HEAD:TEXT)&255));RECT r{(LONG)(410*S),(LONG)(y*S),(LONG)(832*S),(LONG)(490*S)};RECT m=r;DrawTextW(page.dc,x.c_str(),-1,&m,DT_WORDBREAK|DT_NOPREFIX|DT_CALCRECT);DrawTextW(page.dc,x.c_str(),-1,&r,DT_WORDBREAK|DT_NOPREFIX);y+=(m.bottom-m.top)/S+(first?6:10);first=false;}}
  fill({0,496,W,64},BAR);double a=24+write(24,517,T("Moving zones","动态区域"),PLAIN,17,TEXT)+12;toggle(a,516,"moving",st.moving,[]{st.moving=!st.moving;saveState();redraw();},true);a+=68;a+=write(a,517,T("Same size on every race","所有种族大小一致"),PLAIN,17,TEXT)+6;a+=write(a,518,T("(experimental)","（实验）"),PLAIN,15,WARN)+12;toggle(a,516,"size",st.sameSize,[]{if(st.sameSize){st.sameSize=false;saveState();return;}ask={true,T("Experimental: this changes more","实验功能：影响范围更大"),T("It changes the size of everything the game shows at the feet of a player. So also auras and buffs, and also on enemies in PvP. They get smaller on tauren and larger on gnomes.\n\nCharacters keep their size and hitbox. Nobody tested this in a raid or in PvP yet. Something looks wrong? Turn it off and patch again.","它会改变游戏在玩家脚下显示的所有效果的大小，包括光环和增益，也包括 PvP 中的敌人。牛头人脚下的效果会变小，侏儒的会变大。\n\n角色的大小和碰撞范围不变。尚未有人在团队副本或 PvP 中测试过。如有异常，请关闭并重新安装补丁。"),T("Turn it on","开启"),[]{st.sameSize=true;saveState();}};},true);
  bool patchNow=needsPatch();if(!st.off.empty()){wstring o=std::to_wstring(st.off.size())+T(" off, turn on"," 个已关闭，全部开启");link(W-24-(patchNow?148:textWidth(T("In your game","已安装"),PLAIN,16))-20-textWidth(o,MEDIUM,17),517,"all",o,[]{st.off.clear();saveState();redraw();},WARN);}patchButton();}
static void mountPage(){place(*G,"chicken",64,90,260);int n=0;for(auto&m:mounts)n+=isBird(m);write(24,376,std::to_wstring(n)+T(" mounts on your list"," 种坐骑在你的列表中"),BOLD,18,TEXT,340,CENTER);write(44,404,T("Only you see them. An idea by Digits.","只有你自己能看到。创意来自 Digits。"),PLAIN,16,SOFT,300,CENTER);
  write(392,46,T("Choose your chickens","选择小鸡坐骑"),HEADING,32,HEAD);line(392,97,464);double full=0;for(size_t g=0;g<groups.size();g++){full+=54;for(auto&m:mounts)full+=m.group==(int)g?40:0;}
  beginList({392,98,470,398},full);double y=0;for(size_t g=0;g<groups.size();g++){if(seen(y,54)){fill({0,y,455,53},PANEL,0,150);write(12,y+14,wide(groups[g].name),BOLD,17,HEAD,380);toggle(404,y+15,"group"+std::to_string(g),groups[g].on,[g]{bool on=!groups[g].on;groups[g].on=on;string&l=mountLines[groups[g].line];l=l.substr(0,l.rfind(']')+1)+(on?" ON":" OFF");for(auto&m:mounts)if(m.group==(int)g&&m.sign==(on?'+':'+'))sign(m,' ');writeMounts();redraw();},true);fill({0,y+53,455,1},LINE);}y+=54;
    for(size_t i=0;i<mounts.size();i++){auto&m=mounts[i];if(m.group!=(int)g)continue;if(seen(y,40)){bool on=isBird(m);write(26,y+8,wide(m.name),PLAIN,16.5,on?TEXT:SOFT,368);toggle(404,y+8,"mount"+std::to_string(i),on,[i]{auto&m=mounts[i];bool on=!isBird(m);sign(m,on==groups[m.group].on?' ':on?'+':'#');writeMounts();redraw();},true);fill({12,y+39,443,1},LINE);}y+=40;}}endList();
  if(groups.empty())write(392,120,T("chicken-mounts.txt is missing. Unzip the whole folder again.","缺少 chicken-mounts.txt，请重新解压整个文件夹。"),PLAIN,17,WARN,460,WRAP);
  fill({0,496,W,64},BAR);if(!st.birds){double w=write(24,517,T("Chicken mounts are off.","小鸡坐骑已关闭。"),PLAIN,17,WARN);link(24+w+10,517,"on",T("Turn them on","开启"),[]{st.birds=true;saveState();},GOLD);}else link(24,517,"notepad",T("Open the list in Notepad","用记事本打开列表"),[]{ShellExecuteW(win,L"open",mountFile().wstring().c_str(),nullptr,nullptr,SW_SHOWNORMAL);});patchButton();}

static void readPacks(){for(auto&p:packFiles)SFileCloseArchive(p.second);packFiles.clear();packs=testPacks(home);for(auto&p:packs){HANDLE h=nullptr;if(SFileOpenArchive(p.file.string().c_str(),0,STREAM_FLAG_READ_ONLY,&h))packFiles[p.file.filename().string()]=h;}}
static const Class&myClass(){for(auto&c:classes())if(st.cls==c.id)return c;return classes()[0];}
static string testZone(const Caster&c,int i){auto t=st.tests.find(c.id);if(t!=st.tests.end())return t->second;static const char*first[]={"breath","trap","whirl","bomb"};return first[i%4];}
static bool known(const string&z){if(z.empty()||z=="alarm"||findWarning(z))return true;for(auto&p:packs)for(auto&d:p.designs)if(z==p.file.filename().string()+"|"+d.model)return true;return false;}
static void openZones(const Caster&c,int i,Box b){pop=Popup();pop.open=true;pop.id="zone";pop.from=b;pop.title=T(c.name,c.chinese)+T(" shows"," 显示");string k=c.id,now=testZone(c,i);auto add=[&](const string&z){pop.items.push_back({nameOf(z),L"",z==now,[k,z]{st.tests[k]=z;saveState();},z});};for(auto&p:packs)for(auto&d:p.designs)add(p.file.filename().string()+"|"+d.model);std::set<string> had;for(auto&r:raids())for(auto&x:r.rows)if(had.insert(x.id).second)add(x.id);add("");}
static void testPage(){if(packs.empty()&&packFiles.empty())readPacks();turtle("test");heading(T("Test mode","测试模式"),T("Puts zones on your own spells, so you see them anywhere.","把区域放到你自己的法术上，随时随地查看。"));auto&c=myClass();
  auto drop=[&](Box b,const string&id,const wstring&t,function<void()> f){bool h=hot(b,id,f);fill(b,PANEL,6);frame(b,h?SOFT:EDGE,6);write(b.x+14,b.y+(b.h-22)/2,t,PLAIN,16,TEXT,b.w-44);arrow(b.x+b.w-17,b.y+b.h/2,false,SOFT);};
  double y=140;line(364,y,472);write(364,y+13,T("Your class","你的职业"),MEDIUM,17,TEXT);drop({580,y+5,256,38},"class",T(c.name,c.chinese),[]{pop=Popup();pop.open=true;pop.id="class";pop.from={580,145,256,38};pop.title=T("Your class","你的职业");for(auto&k:classes()){string id=k.id;pop.items.push_back({T(k.name,k.chinese),L"",id==myClass().id,[id]{st.cls=id;saveState();}});}});y+=48;
  for(int i=0;i<(int)c.casters.size();i++,y+=48){auto&k=c.casters[i];string z=testZone(k,i);if(!known(z))z="";line(364,y,472);if(!z.empty())showZone({364,y+5,38,38},z,true,false,pose(z));write(412,y+13,T(k.name,k.chinese),MEDIUM,17,TEXT,164);Box b{580,y+5,256,38};drop(b,"zone"+std::to_string(i),nameOf(z),[&k,i,b]{openZones(k,i,b);});}line(364,y,472);
  double w=link(364,y+9,"add",T("Add a test file","添加测试文件"),[]{wstring p=choose(false);if(!p.empty())addTestFile(p);},GOLD,16,PLAIN);link(364+w+24,y+9,"web",net==LOADING?T("Looking...","正在查找…"):T("Get new tests from GitHub","从 GitHub 获取新测试"),net==LOADING?function<void()>():getTests,GOLD,16,PLAIN);size_t n=0;for(auto&p:packs)n+=p.designs.size();if(n)write(686,y+9,std::to_wstring(n)+(n==1?T(" new design"," 个新设计"):T(" new designs"," 个新设计")),PLAIN,16,SOFT,150,RIGHT);
  button({364,436,196,56},"main",T("Patch and test","安装并测试"),L"",[]{patch(true);});footer();}

static void popup(){if(!pop.open)return;ox=oy=0;const double rh=38;double top=pop.title.empty()?8:40,full=rh*pop.items.size(),most=std::min(full,346.),h=top+most+8,w=std::max(pop.from.w,pop.id=="zone"?380.:pop.from.w),x=std::min(pop.from.x,W-16-w),y=pop.from.y-h-8;if(y<52)y=std::min(pop.from.y+pop.from.h+6,H-h-8);if(y<44)y=44;
  hots.clear();hots.push_back({{0,0,W,H},"outside",[]{pop.open=false;redraw();},0,false});hots.push_back({{x,y,w,h},"panel",nullptr,0,false});fill({x-2,y+4,w+4,h+2},0,10,90);fill({x,y,w,h},PANEL,8);frame({x,y,w,h},EDGE,8);if(!pop.title.empty())write(x+18,y+10,pop.title,PLAIN,15,SOFT,w-30);
  pop.scroll=std::max(0.,std::min(pop.scroll,full-most));Box b{x,y+top,w,most};clip=b;auto r=R(b);G->SetClip(r);IntersectClipRect(page.dc,(int)r.X,(int)r.Y,(int)r.GetRight(),(int)r.GetBottom());oy=b.y-pop.scroll;ox=x;
  for(size_t i=0;i<pop.items.size();i++){double q=rh*i;if(q+rh<=pop.scroll||q>=pop.scroll+most)continue;auto&m=pop.items[i];bool o=hot({6,q+1,w-12,rh-2},"item"+std::to_string(i),[i]{auto f=pop.items[i].pick;pop.open=false;f();redraw();});if(m.on||o)fill({6,q+1,w-12,rh-2},m.on?0x294F48:0x24463F,5);bool other=m.note==L"*";if(!m.zone.empty()){double top=q+4+oy;if(top>=b.y&&top+30<=b.y+b.h)showZone({12,q+4,30,30},m.zone,true,false,pose(m.zone));}else if(!other&&pop.id!="zone"){gp::Pen p(C(m.on?GOLD:SOFT),float((m.on?3.4:1.2)*S));float d=float(m.on?8.6:11.);G->DrawEllipse(&p,float((x+25-d/2)*S),float((q+rh/2+oy-d/2)*S),float(d*S),float(d*S));}write(pop.id=="zone"?54:42,q+8,m.text,PLAIN,16.5,other?GOLD:TEXT,w-70-(m.note.empty()?0:80));if(!m.note.empty()&&!other)write(w-110,q+9,m.note,PLAIN,15,SOFT,94,RIGHT);}
  ox=oy=0;G->Flush(gp::FlushIntentionSync);G->ResetClip();SelectClipRgn(page.dc,nullptr);clip={0,0,W,H};if(full>most+1){double k=std::max(30.,most*most/full);fill({x+w-7,b.y+(most-k)*pop.scroll/(full-most),4,k},EDGE,2);}}

static void askBox(){if(!ask.open)return;ox=oy=0;clip={0,0,W,H};hots.clear();hots.push_back({{0,0,W,H},"outside",[]{ask.open=false;},0,false});fill({0,0,W,H},0x06100F,0,170);Box b=ask.text.size()>110?Box{200,115,480,330}:Box{210,170,460,200};hots.push_back({b,"panel",nullptr,0,false});fill(b,PANEL,12);frame(b,EDGE,12);G->Flush(gp::FlushIntentionSync);
  auto block=[&](double y,const wstring&s,Face f,double z,Col c,double h){SelectObject(page.dc,font(f,z));SetTextColor(page.dc,RGB(c>>16,c>>8&255,c&255));RECT r{(LONG)((b.x+28)*S),(LONG)(y*S),(LONG)((b.x+b.w-28)*S),(LONG)((y+h)*S)};DrawTextW(page.dc,s.c_str(),-1,&r,DT_WORDBREAK|DT_NOPREFIX);};block(b.y+22,ask.title,BOLD,19,HEAD,30);block(b.y+58,ask.text,PLAIN,16.5,TEXT,b.h-132);
  button({b.x+28,b.y+b.h-68,150,46},"yes",ask.yes,L"",[]{ask.open=false;ask.go();});if(ask.yes!=T("OK","好"))link(b.x+206,b.y+b.h-56,"no",T("Leave it off","保持关闭"),[]{ask.open=false;});}
static void drawPage(){hots.clear();movers.clear();ox=oy=0;clip={0,0,W,H};G->Clear(C(BG));if(busy||patchNext)workingPage();else if(where=="find")findPage();else if(where=="pick")pickPage();else if(where=="mounts")mountPage();else if(where=="tester")testPage();else if(where=="done")donePage();else if(where=="problem")problemPage();else homePage();
  titleBar();if(pop.open){G->Flush(gp::FlushIntentionSync);GdiFlush();for(auto&m:movers)m.draw(page,*G);movers.clear();popup();}else if(ask.open){G->Flush(gp::FlushIntentionSync);GdiFlush();for(auto&m:movers)m.draw(page,*G);movers.clear();askBox();}
  if(keys&&!focus.empty())for(auto&h:hots)if(h.id==focus)frame({h.b.x-2,h.b.y-2,h.b.w+4,h.b.h+4},0xFFF6DC,h.round+2,2);G->Flush(gp::FlushIntentionSync);GdiFlush();}
static void drawMovers(HDC to){if(movers.empty())return;gp::Graphics g(back.dc);g.SetSmoothingMode(gp::SmoothingModeAntiAlias);for(auto&m:movers){int x=std::max(0,(int)std::floor(m.b.x*S)-8),y=std::max(0,(int)std::floor(m.b.y*S)-8),w=std::min(page.w-x,(int)std::ceil(m.b.w*S)+16),h=std::min(page.h-y,(int)std::ceil(m.b.h*S)+16);BitBlt(back.dc,x,y,w,h,page.dc,x,y,SRCCOPY);GdiFlush();m.draw(back,g);g.Flush(gp::FlushIntentionSync);
    if(keys&&!focus.empty())for(auto&q:hots)if(q.id==focus&&q.b.x<m.b.x+m.b.w&&q.b.x+q.b.w>m.b.x&&q.b.y<m.b.y+m.b.h&&q.b.y+q.b.h>m.b.y){gp::GraphicsPath p;rounded(p,gp::RectF(float((q.b.x-1)*S),float((q.b.y-1)*S),float((q.b.w+2)*S),float((q.b.h+2)*S)),float((q.round+2)*S));gp::Pen n(C(0xFFF6DC),float(2*S));g.DrawPath(&n,&p);g.Flush(gp::FlushIntentionSync);}
    BitBlt(to,x,y,w,h,back.dc,x,y,SRCCOPY);}}

// ---- doing the work

static Options wishes(bool test){Options o;o.home=home;o.game=st.game;o.visuals=st.danger;o.chickens=st.birds;o.moving=st.moving;o.sameSize=st.sameSize;o.off=st.off;if(test){int i=0;for(auto&c:myClass().casters){string z=testZone(c,i++);if(z.empty()||!known(z))continue;size_t k=z.find('|');if(k==string::npos)o.test.push_back({c.id,z,{},"",""});else {string title;for(auto&p:packs)for(auto&d:p.designs)if(z==p.file.filename().string()+"|"+d.model)title=d.name;o.test.push_back({c.id,z,home/"tests"/z.substr(0,k),z.substr(k+1),title});}}}return o;}
static void run(Options o){if(busy)return;if(worker.joinable())worker.join();stepNow=0;shown=0;problem.clear();facts.clear();started=false;pop.open=false;busy=true;undoing=o.undo;redraw();
  if(assets){SFileCloseArchive(assets);assets=nullptr;}
  worker=std::thread([o]{string bad;onStep=[](int n){PostMessageW(win,WM_APP+1,n,0);};openLog(o.home);try{rebuild(o);}catch(std::exception&e){bad=e.what();if(bad.empty())bad="unknown";}if(!bad.empty()){std::ofstream f(o.home/"rebuild-log.txt",std::ios::app);f<<"\nSTOPPED: "<<bad<<"\nYour current patch-O.mpq was not changed.\n";}closeLog();PostMessageW(win,WM_APP+2,0,(LPARAM)new string(bad));});}
// First the newest visuals, then the patch. Without internet, or when GitHub does not answer, it goes on with what you have.
static void patchNow(){patchNext=false;run(wishes(testRun));}
static void patch(bool test){if(busy||patchNext)return;testRun=test;offline=false;tookOut=!test&&nothing()&&!fresh&&st.choices!="undone"&&dirty();if((nothing()&&!test)||net==NEWEST||net==PROGRAM){patchNow();return;}patchNext=true;pop.open=false;if(net==NEWER)getUpdate();else if(net!=LOADING)lookForUpdate(false);redraw();}
static void undo(){Options o;o.home=home;o.game=st.game;o.undo=true;testRun=tookOut=false;run(o);}
static void openAssets(){if(!assets)SFileOpenArchive((home/"raid-visuals-assets.mpq").string().c_str(),0,STREAM_FLAG_READ_ONLY,&assets);}
static void play(){string l=loader();if(l.empty()){openLoaders();redraw();return;}fs::path p(l),r=root();if(!p.is_absolute())p=r/p;SHELLEXECUTEINFOW e{};e.cbSize=sizeof e;e.fMask=SEE_MASK_NOASYNC;e.hwnd=win;e.lpVerb=L"open";wstring f=p.wstring(),d=r.wstring();e.lpFile=f.c_str();e.lpDirectory=d.c_str();e.nShow=SW_SHOWNORMAL;bool ok=ShellExecuteExW(&e);if(ok){started=true;startedAt=GetTickCount64();if(where!="done")facts.clear();problem.clear();go("done");}}
static void finished(const string&bad){bool wasUndo=undoing;busy=false;undoing=false;openAssets();if(!bad.empty()){problem=bad;problem[0]=(char)toupper((unsigned char)problem[0]);go("problem");return;}
  if(wasUndo){problem="undo";st.undone=true;string p=fingerprint();if(!p.empty()&&p==st.before.print){st.print=p;st.choices=st.before.choices;st.with=st.before.with;st.tested=st.before.tested;bool in=st.choices.rfind("zones",0)==0;facts={st.tested?T("This is a test patch. Patch again before you raid.","这是测试补丁。团队副本前请重新安装补丁。"):in?T("Your danger zones are in it, so you can play.","其中包含危险区域，可以直接开始游戏。"):T("It has no danger zones. Want them? Patch again.","其中没有危险区域。需要的话请重新安装补丁。")};}
    else{facts={T("Want your visuals back? Patch again.","想恢复效果？重新安装补丁即可。")};st.print=st.print.empty()?"none":st.print;st.choices="undone";st.with=graphics;st.tested=false;}st.before={};saveState();lookAtGame();go("done");return;}
  auto many=[](size_t n,const char*one,const char*more,const char*zh){string s=std::to_string(n);return T((s+(n==1?one:more)).c_str(),(s+zh).c_str());};
  if(outcome.hidden+outcome.added)facts.push_back(many(std::max(outcome.hidden,outcome.added)," thing that your mods hide is back"," things that your mods hide are back"," 个被隐藏的内容已恢复"));if(outcome.repaired)facts.push_back(many(outcome.repaired," broken creature repaired"," broken creatures repaired"," 个损坏的生物已修复"));
  if(offline)facts.push_back(T("Could not get an update, so these are from version ","未能获取更新，当前效果版本为 ")+wide(graphics));if(outcome.warnings)facts.push_back(many(outcome.warnings," warning. Look in rebuild-log.txt"," warnings. Look in rebuild-log.txt"," 条警告，请查看 rebuild-log.txt"));if(outcome.saved)facts.push_back(T("Your old patch is saved, so you can undo this","旧补丁已保存，可以撤销"));if(facts.size()>3)facts.resize(3);
  if(testRun){facts.clear();int i=0;for(auto&c:myClass().casters){string z=testZone(c,i++);if(!z.empty()&&known(z))facts.push_back(T(c.name,c.chinese)+T(" shows "," 显示 ")+nameOf(z));}}
  st.before={st.print,st.choices,st.with,st.tested};st.undone=false;st.tested=testRun;st.choices=choices();st.with=graphics;st.print=fingerprint();bool look=!testRun&&st.danger&&st.seen!=graphics;if(!testRun)st.seen=graphics;saveState();lookAtGame();
  if(testRun||look||tookOut){started=false;go("done");}else{go("done");play();}FlashWindow(win,TRUE);}
static void addTestFile(const fs::path&p){std::error_code ec;if(low(p.extension().string())!=".mpq")return;for(auto&q:packFiles)SFileCloseArchive(q.second);packFiles.clear();packs.clear();fs::create_directories(home/"tests",ec);fs::path to=home/"tests"/p.filename();if(!fs::equivalent(p,to,ec))fs::copy_file(p,to,fs::copy_options::overwrite_existing,ec);bool ok=false;auto v=testPacks(home);for(auto&x:v)ok|=x.file.filename()==to.filename();
  if(!ok)MessageBoxW(win,T("This is not a test file. A test file comes from the page of this project and has \"test\" in its name.","这不是测试文件。测试文件来自本项目的页面，名称中带有 test。").c_str(),TITLE,MB_ICONINFORMATION);go("tester");}

// ---- GitHub. Only after a click something is downloaded, and it is only used with the right SHA-256.

static void readGraphics(){auto d=readFrom(assets,"version.txt");string v(d.begin(),d.end());v=v.substr(0,v.find_first_of("\r\n "));graphics=v.empty()?VERSION:v;readVisuals(readFrom(assets,"visuals.txt"));raid=row=0;}
struct Reply{int state;string text;Online online;};
static void ask_(function<Reply()> work){if(web.joinable())web.join();percent=0;net=LOADING;redraw();web=std::thread([work]{auto*r=new Reply();try{*r=work();}catch(std::exception&e){r->state=FAILED;r->text=e.what();}PostMessageW(win,WM_APP+3,0,(LPARAM)r);});}
static void lookForUpdate(bool asked){if(net==LOADING)return;ask_([asked]{try{Online o=newestRelease();return Reply{!newer(o.version,graphics)?NEWEST:o.file.empty()?PROGRAM:NEWER,"",o};}catch(...){if(asked)throw;return Reply{QUIET,"offline",{}};}});}
static void getUpdate(){if(net==LOADING||busy)return;Online o=found;ask_([o]{fs::path p=home/"new-assets.mpq";getFile(o,p,[](int n){if(n!=percent){percent=n;PostMessageW(win,WM_APP+4,0,0);}});return Reply{NEWEST,"file",o};});}
static void getTests(){if(net==LOADING||busy)return;ask_([]{auto v=onlineTests();std::error_code ec;fs::create_directories(home/"tests",ec);int n=0;for(auto&o:v){fs::path p=home/"tests"/o.file;if(sha256(p)==o.sha256)continue;fs::path q=home/"tests"/(o.file+".new");getFile(o,q,[](int){});n++;}return Reply{QUIET,"tests "+std::to_string(n),{}};});}
static void answer(Reply&r){if(busy&&!r.text.empty()&&r.state!=FAILED){Sleep(40);PostMessageW(win,WM_APP+3,0,(LPARAM)new Reply(r));return;}      // first the patch, then the new files
  net=r.state;netText=r.text;std::error_code ec;bool then=patchNext;if(r.text=="offline")netText.clear();if(!r.online.version.empty())found=r.online;
  if(then&&r.text!="file"){if(net==NEWER){getUpdate();return;}offline=net==FAILED||r.text=="offline";patchNow();return;}
  if(r.text=="file"){fs::path p=home/"new-assets.mpq",to=home/"raid-visuals-assets.mpq";HANDLE h=nullptr;bool ok=SFileOpenArchive(p.string().c_str(),0,STREAM_FLAG_READ_ONLY,&h);if(ok){ok=!readFrom(h,"edits.txt").empty()&&!readFrom(h,"version.txt").empty()&&readVisuals(readFrom(h,"visuals.txt"));SFileCloseArchive(h);}
    if(ok){if(assets){SFileCloseArchive(assets);assets=nullptr;}ok=MoveFileExW(p.wstring().c_str(),to.wstring().c_str(),MOVEFILE_REPLACE_EXISTING|MOVEFILE_WRITE_THROUGH);openAssets();readGraphics();zones().clear();}
    if(!ok){fs::remove(p,ec);net=FAILED;netText="the new file does not work";openAssets();readGraphics();}if(then){offline=!ok;patchNow();return;}go("home");return;}
  if(r.text.rfind("tests ",0)==0){for(auto&q:packFiles)SFileCloseArchive(q.second);packFiles.clear();packs.clear();zones().clear();for(auto&e:fs::directory_iterator(home/"tests",ec))if(e.path().extension()==".new"){fs::path to=e.path();to.replace_extension();MoveFileExW(e.path().wstring().c_str(),to.wstring().c_str(),MOVEFILE_REPLACE_EXISTING);}readPacks();
    if(where=="tester"){int n=atoi(r.text.c_str()+6);ask={true,n?T("New tests are ready","新测试已就绪"):T("No new tests","没有新测试"),n?T("You find them at the top of each list, with \"New\" in front.","它们在每个列表的顶部，名称前有“新”。"):T("There is nothing on GitHub that you do not have yet.","GitHub 上没有你尚未拥有的内容。"),T("OK","好"),[]{}};}redraw();return;}
  if(!r.online.version.empty())found=r.online;if(net==FAILED&&where=="tester"){ask={true,T("That did not work","未能成功"),wide(netText),T("OK","好"),[]{}};net=QUIET;}redraw();}

// ---- Windows

static Hot*under(double x,double y){for(size_t i=hots.size();i-->0;){auto&h=hots[i];if(x>=h.b.x&&x<h.b.x+h.b.w&&y>=h.b.y&&y<h.b.y+h.b.h)return&h;}return nullptr;}
static void press(const string&id){for(auto&h:hots)if(h.id==id){if(h.go){auto f=h.go;f();redraw();}return;}}
static void sizeTo(double s,int x,int y,bool move){S=s;int w=(int)std::lround(W*S),h=(int)std::lround(H*S);G.reset();page.make(w,h);back.make(w,h);G=std::make_unique<gp::Graphics>(page.dc);G->SetSmoothingMode(gp::SmoothingModeAntiAlias);SetWindowPos(win,nullptr,x,y,w,h,SWP_NOZORDER|SWP_NOACTIVATE|(move?0:SWP_NOMOVE));redraw();}
static double fits(double s,HMONITOR m){MONITORINFO i{};i.cbSize=sizeof i;GetMonitorInfoW(m,&i);return std::max(.6,std::min({s,(i.rcWork.right-i.rcWork.left)/(double)W,(i.rcWork.bottom-i.rcWork.top)/(double)H}));}
static bool barHeld=false;
static void dragBar(double y){Box b=list.b;double h=std::max(40.,b.h*b.h/list.full);list.scroll=(y-b.y-h/2)/(b.h-h)*(list.full-b.h);redraw();}
static LRESULT CALLBACK proc(HWND w,UINT m,WPARAM a,LPARAM b){double x=GET_X_LPARAM(b)/S,y=GET_Y_LPARAM(b)/S;switch(m){
  case WM_PAINT:{PAINTSTRUCT p;HDC d=BeginPaint(w,&p);drawPage();BitBlt(back.dc,0,0,page.w,page.h,page.dc,0,0,SRCCOPY);BitBlt(d,0,0,page.w,page.h,page.dc,0,0,SRCCOPY);drawMovers(d);EndPaint(w,&p);return 0;}
  case WM_ERASEBKGND:return 1;
  case WM_TIMER:if(started&&where=="done"){static ULONGLONG shown=0;if(GetTickCount64()-startedAt>=STARTING&&shown!=startedAt){shown=startedAt;redraw();}}if(started&&!busy&&where=="done"&&GetTickCount64()-startedAt>1500&&(FindWindowW(nullptr,L"World of Warcraft")||FindWindowW(L"GxWindowClassD3d",nullptr)||FindWindowW(L"GxWindowClassOpenGl",nullptr))){PostMessageW(w,WM_CLOSE,0,0);return 0;}
    if(!movers.empty()&&!IsIconic(w)&&(busy||GetForegroundWindow()==w)){HDC d=GetDC(w);drawMovers(d);ReleaseDC(w,d);}return 0;
  case WM_MOUSEMOVE:{if(barHeld){dragBar(y);return 0;}TRACKMOUSEEVENT t{sizeof t,TME_LEAVE,w,0};TrackMouseEvent(&t);Hot*h=under(x,y);string id=h?h->id:"";if(id!=hover){hover=id;redraw();}return 0;}
  case WM_MOUSELEAVE:if(!hover.empty()){hover.clear();redraw();}return 0;
  case WM_SETCURSOR:if(LOWORD(b)==HTCLIENT){POINT p;GetCursorPos(&p);ScreenToClient(w,&p);Hot*h=under(p.x/S,p.y/S);SetCursor(LoadCursorW(nullptr,h&&h->go&&h->id!="turtle"&&h->id!="outside"?(LPCWSTR)IDC_HAND:(LPCWSTR)IDC_ARROW));return TRUE;}break;
  case WM_LBUTTONDOWN:{if(keys){keys=false;redraw();}Hot*h=under(x,y);if(h&&h->drag){barHeld=true;SetCapture(w);dragBar(y);return 0;}if(h&&h->go){string id=h->id;press(id);focus=pop.open||ask.open?"":id;return 0;}if(!h&&(y<48||where=="home")){ReleaseCapture();SendMessageW(w,WM_NCLBUTTONDOWN,HTCAPTION,0);}return 0;}
  case WM_LBUTTONUP:if(barHeld){barHeld=false;ReleaseCapture();}return 0;
  case WM_MOUSEWHEEL:{double d=GET_WHEEL_DELTA_WPARAM(a)/120.*60;if(pop.open)pop.scroll-=d;else if(where=="pick"||where=="mounts")list.scroll-=d;redraw();return 0;}
  case WM_KEYDOWN:{if(a==VK_ESCAPE){if(ask.open)ask.open=false;else if(pop.open)pop.open=false;else if(!busy&&!patchNext&&where!="home"&&where!="find")go("home");redraw();return 0;}
    if(a==VK_TAB||a==VK_DOWN||a==VK_UP){vector<string> v;for(auto&h:hots)if(h.go&&h.id!="outside"&&h.id!="turtle")v.push_back(h.id);if(v.empty())return 0;bool backward=a==VK_UP||(a==VK_TAB&&GetKeyState(VK_SHIFT)<0);auto i=std::find(v.begin(),v.end(),focus);size_t n=v.size(),k=i==v.end()?(backward?n-1:0):((i-v.begin())+(backward?n-1:1))%n;bool wrap=i!=v.end()&&(backward?k==n-1:k==0);
      // At the end of what you see in a list, go on with the rest of it
      auto inList=[&](const string&s){return s.rfind("row",0)==0||s.rfind("off",0)==0||s.rfind("mount",0)==0||s.rfind("group",0)==0||s.rfind("item",0)==0;};if(!focus.empty()&&inList(focus)&&(wrap||!inList(v[k]))){double&s=pop.open?pop.scroll:list.scroll;double was=s;s+=backward?-60:60;keys=true;drawPage();if(std::fabs(s-was)>1){vector<string> u;for(auto&h:hots)if(inList(h.id)&&h.go)u.push_back(h.id);auto j=std::find(u.begin(),u.end(),focus);if(j!=u.end()){if(backward&&j!=u.begin())focus=*--j;else if(!backward&&j+1!=u.end())focus=*++j;}redraw();return 0;}}
      focus=v[k];keys=true;redraw();return 0;}
    if((a==VK_RETURN||a==VK_SPACE)&&!busy){string id=focus.empty()?ask.open?"yes":"main":focus;keys=!focus.empty();press(id);return 0;}
    if((a==VK_LEFT||a==VK_RIGHT)&&where=="pick"&&!pop.open&&!ask.open){step(a==VK_LEFT?-1:1);return 0;}return 0;}
  case WM_DROPFILES:{HDROP d=(HDROP)a;wchar_t p[2048];if(DragQueryFileW(d,0,p,2048)&&!busy&&!patchNext)addTestFile(p);DragFinish(d);return 0;}
  case WM_ACTIVATE:if(LOWORD(a)!=WA_INACTIVE&&!busy&&win&&where=="home"){lookAtGame();redraw();}return 0;
  case WM_DPICHANGED:{RECT*r=(RECT*)b;sizeTo(fits(LOWORD(a)/96.,MonitorFromRect(r,MONITOR_DEFAULTTONEAREST)),r->left,r->top,true);return 0;}
  case WM_APP+1:stepNow=(int)a;redraw();return 0;
  case WM_APP+2:{std::unique_ptr<string> s((string*)b);finished(*s);return 0;}
  case WM_APP+3:{std::unique_ptr<Reply> r((Reply*)b);answer(*r);return 0;}
  case WM_APP+4:redraw();return 0;
  case WM_CLOSE:if(busy){MessageBeep(MB_ICONWARNING);return 0;}DestroyWindow(w);return 0;
  case WM_DESTROY:PostQuitMessage(0);return 0;}
  return DefWindowProcW(w,m,a,b);}

int WINAPI WinMain(HINSTANCE inst,HINSTANCE,LPSTR,int show){
  {wchar_t b[2048];GetModuleFileNameW(nullptr,b,2048);home=fs::path(b).parent_path();}
  int n=0;LPWSTR*v=CommandLineToArgvW(GetCommandLineW(),&n);string shot;if(n>1&&wstring(v[1])!=L"--window"){   // with options, it works in the command prompt you started it from
    if(AttachConsole(ATTACH_PARENT_PROCESS)||GetStdHandle(STD_OUTPUT_HANDLE)){if(GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))==FILE_TYPE_UNKNOWN||GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))==FILE_TYPE_CHAR){FILE*f;freopen_s(&f,"CONOUT$","w",stdout);freopen_s(&f,"CONOUT$","w",stderr);}}vector<string> s;for(int i=0;i<n;i++)s.push_back(narrow(v[i]));vector<char*> p;for(auto&x:s)p.push_back(&x[0]);return commandLine(n,p.data());}
  HANDLE one=CreateMutexW(nullptr,TRUE,L"RaidVisualsRebuildWindow");if(GetLastError()==ERROR_ALREADY_EXISTS){if(HWND o=FindWindowW(L"RaidVisualsRebuild",nullptr)){ShowWindow(o,SW_RESTORE);SetForegroundWindow(o);}return 0;}
  CoInitializeEx(nullptr,COINIT_APARTMENTTHREADED);gp::GdiplusStartupInput gi;ULONG_PTR token;gp::GdiplusStartup(&token,&gi,nullptr);for(const char*f:{"Marcellus","AlegreyaSans","AlegreyaSansMedium","AlegreyaSansBold"})if(HRSRC h=FindResourceA(nullptr,f,(LPCSTR)RT_RCDATA)){DWORD c=0;AddFontMemResourceEx(LockResource(LoadResource(nullptr,h)),SizeofResource(nullptr,h),nullptr,&c);}
  openAssets();readGraphics();loadState();
  // The game around this folder comes first. Someone who copies the tool to a second game brings the settings of the first one along.
  {fs::path here=findData(home);std::error_code ec;if(!here.empty()){here=here.parent_path();if(!st.game.empty()&&!fs::equivalent(here,st.game,ec)){st.print=st.choices=st.with=st.seen="";st.before={};st.tested=st.undone=false;if(fs::path(st.loader).is_absolute())st.loader="";}st.game=here;}else if(findData(st.game).empty())st.game.clear();}
  {std::error_code ec;fs::remove(home/"new-assets.mpq.part",ec);}
  WNDCLASSEXW c{};c.cbSize=sizeof c;c.lpfnWndProc=proc;c.hInstance=inst;c.hIcon=LoadIconW(inst,MAKEINTRESOURCEW(1));c.hIconSm=(HICON)LoadImageW(inst,MAKEINTRESOURCEW(1),IMAGE_ICON,GetSystemMetrics(SM_CXSMICON),GetSystemMetrics(SM_CYSMICON),0);c.hCursor=LoadCursorW(nullptr,(LPCWSTR)IDC_ARROW);c.lpszClassName=L"RaidVisualsRebuild";RegisterClassExW(&c);
  HDC sc=GetDC(nullptr);double s=GetDeviceCaps(sc,LOGPIXELSX)/96.;ReleaseDC(nullptr,sc);POINT p{};GetCursorPos(&p);HMONITOR mon=MonitorFromPoint(p,MONITOR_DEFAULTTOPRIMARY);s=fits(s,mon);MONITORINFO mi{};mi.cbSize=sizeof mi;GetMonitorInfoW(mon,&mi);int w=(int)(W*s),h=(int)(H*s);
  page.make(w,h);HWND q=CreateWindowExW(WS_EX_ACCEPTFILES,L"RaidVisualsRebuild",TITLE,WS_POPUP|WS_SYSMENU|WS_MINIMIZEBOX|WS_CLIPCHILDREN,(mi.rcWork.left+mi.rcWork.right-w)/2,(mi.rcWork.top+mi.rcWork.bottom-h)/2,w,h,nullptr,nullptr,inst,nullptr);win=q;
  {DWORD round=2;DwmSetWindowAttribute(win,33,&round,sizeof round);MARGINS g{0,0,0,1};DwmExtendFrameIntoClientArea(win,&g);}
  if(st.game.empty())where="find";else lookAtGame();sizeTo(s,0,0,false);ShowWindow(win,show);SetTimer(win,1,33,nullptr);lookForUpdate(false);
  MSG m;while(GetMessageW(&m,nullptr,0,0)>0){TranslateMessage(&m);DispatchMessageW(&m);}
  if(worker.joinable())worker.join();if(web.joinable())web.detach();if(assets)SFileCloseArchive(assets);G.reset();if(one)CloseHandle(one);ExitProcess(0);}
