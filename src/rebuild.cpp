// Rebuilds the raid visuals patch (patch-O.mpq) for servers with custom content on top of the
// game tables that are installed right now. WoW 1.12.1 only.
#include "StormLib.h"
#include "engine.h"
#include <algorithm>
#include <array>
#include <functional>
#include <cstdio>
#include <cstdarg>
#include <cstdint>
#include <cstring>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
#include "picture.h"
namespace fs=std::filesystem;
using std::string; using std::vector; typedef uint32_t u32;

static FILE*g_log=nullptr;
static std::string g_root;   // game folder: shown on screen, kept out of the log so it can be shared
static void logLine(const char*t){if(!g_log)return;std::string s(t);if(!g_root.empty())for(size_t p;(p=s.find(g_root))!=std::string::npos;)s.replace(p,g_root.size(),"<game folder>");fputs(s.c_str(),g_log);fputc('\n',g_log);fflush(g_log);}
static void say(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);fputs(b,stdout);fputc('\n',stdout);fflush(stdout);logLine(b);}
static void note(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);logLine(b);}
static int g_warnings=0;
std::function<void(int)> onStep;Outcome outcome;
static void step(int n){if(onStep)onStep(n);}
void openLog(const fs::path&home){closeLog();g_log=fopen((home/"rebuild-log.txt").string().c_str(),"w");}
void closeLog(){if(g_log)fclose(g_log);g_log=nullptr;}
static void warn(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);g_warnings++;say("   ! %s",b);}
// "3, 5, 10-14" keeps long lists of IDs readable
static string ranges(vector<u32> v){std::sort(v.begin(),v.end());string o;for(size_t i=0;i<v.size();){size_t j=i;while(j+1<v.size()&&v[j+1]<=v[j]+1)j++;if(!o.empty())o+=", ";o+=std::to_string(v[i]);if(v[j]!=v[i])o+="-"+std::to_string(v[j]);i=j+1;}return o;}
static void noteIds(const char*what,const vector<u32>&v){logLine((string("     ")+what+": "+ranges(v)).c_str());}
static string low(string s){for(auto&c:s)c=(char)tolower((unsigned char)c);return s;}

// The list of visuals, from visuals.txt in raid-visuals-assets.mpq
static Visuals list_;const Visuals&visuals(){return list_;}
bool readVisuals(const vector<char>&d){string all(d.begin(),d.end());if(all==list_.text&&!all.empty())return true;Visuals v;v.text=all;std::istringstream in(all);string l;auto split=[](const string&s,char c){vector<string> p;std::istringstream i(s);string x;while(std::getline(i,x,c))p.push_back(x);return p;};
  try{while(std::getline(in,l)){if(!l.empty()&&l.back()=='\r')l.pop_back();if(l.empty()||l[0]=='#')continue;auto p=split(l,'\t');const string k=p[0];
      if(k=="zone"){Warning w;w.id=p.at(1);w.model=p.at(2);for(auto&f:split(p.at(3),',')){w.moves|=f=="moves";w.dot|=f=="dot";w.cross|=f=="cross"||f=="alarm";w.lies|=f=="lies";w.done|=f=="done";}w.round=std::stof(p.at(4));w.pose=std::stof(p.at(5));if(w.round<.1f)return false;if(p.at(6)!="-")for(auto&s:split(p[6],',')){size_t c=s.find(':');w.spells.push_back(std::stoul(s));if(c!=string::npos)v.plain[w.spells.back()]=std::stoul(s.substr(c+1));}v.zones.push_back(w);}
      else if(k=="feet")v.feet.push_back({p.at(1),p.at(2),std::stof(p.at(3))});else if(k=="raid")v.raids.push_back({{p.at(1),p.at(2)},{},{}});
      else if(k=="row"){if(v.raids.empty())return false;v.raids.back().rows.push_back({p.at(1),{p.at(2),p.at(3)},{p.at(4),p.at(5)},{p.at(6),p.at(7)}});}else if(k=="about"){if(v.raids.empty())return false;v.raids.back().about={p.at(1),p.at(2)};}}}      // a kind of line from a later version is left out
  catch(...){return false;}
  if(v.raids.empty())return false;for(auto&r:v.raids){if(r.rows.empty())return false;for(auto&x:r.rows)if(std::none_of(v.zones.begin(),v.zones.end(),[&](const Warning&w){return w.id==x.id;}))return false;}list_=v;return true;}
const Warning*findWarning(const string&id){for(auto&w:list_.zones)if(id==w.id)return&w;return nullptr;}
static bool isObject(const Warning&w){return low(w.model).rfind("spells\\",0)!=0;}      // an object in the world, not the look of a spell

struct Dbc{
  u32 fields=0; vector<vector<u32>> rows; string str; std::unordered_map<u32,size_t> id;
  static Dbc parse(const vector<char>&d,const string&what){
    if(d.size()<20||memcmp(d.data(),"WDBC",4))throw std::runtime_error(what+" is not a valid table");
    u32 h[4];memcpy(h,d.data()+4,16);
    if(h[1]==0||h[2]!=h[1]*4||20+(uint64_t)h[0]*h[2]+h[3]>d.size())throw std::runtime_error(what+" has an unexpected layout");
    Dbc t;t.fields=h[1];t.rows.reserve(h[0]);
    for(u32 i=0;i<h[0];i++){vector<u32>r(h[1]);memcpy(r.data(),d.data()+20+(size_t)i*h[2],h[2]);t.id.emplace(r[0],t.rows.size());t.rows.push_back(std::move(r));}
    t.str.assign(d.data()+20+(size_t)h[0]*h[2],h[3]);if(t.str.empty())t.str.push_back('\0');return t;}
  string text(u32 o)const{return o<str.size()?string(str.c_str()+o):string();}
  std::unordered_map<string,u32> cache;
  u32 add(const string&s){if(s.empty())return 0;auto i=cache.find(s);if(i!=cache.end())return i->second;u32 o=(u32)str.size();str+=s;str.push_back('\0');cache[s]=o;return o;}
  void push(vector<u32> r){id.emplace(r[0],rows.size());rows.push_back(std::move(r));}
  vector<char> bytes()const{u32 h[4]={(u32)rows.size(),fields,fields*4,(u32)str.size()};vector<char>o(20+(size_t)h[0]*h[2]+str.size());memcpy(&o[0],"WDBC",4);memcpy(&o[4],h,16);size_t p=20;for(auto&r:rows){memcpy(&o[p],r.data(),h[2]);p+=h[2];}memcpy(&o[p],str.data(),str.size());return o;}
};
struct Table{const char*name;u32 fields;vector<int> text;int label;bool keepExtras;};
static vector<int> rng(std::initializer_list<std::pair<int,int>> l){vector<int>v;for(auto&p:l)for(int i=p.first;i<=p.second;i++)v.push_back(i);return v;}
static const vector<Table> TABLES={
 {"AreaTrigger",10,{},-1,false},{"CreatureModelData",16,{2},2,true},{"CreatureSoundData",30,{},-1,true},
 {"SoundEntries",29,rng({{2,12},{23,23}}),2,true},{"Spell",173,rng({{120,127},{129,136},{138,145},{147,154}}),120,false},
 {"SpellIcon",2,{1},1,false},{"SpellVisual",16,{},-1,false},{"SpellVisualEffectName",5,{1,2},1,false},{"SpellVisualKit",35,{},-1,false}};

struct Mpq{HANDLE h=nullptr;string name;bool letter=false;
  bool open(const fs::path&p){name=p.filename().string();return SFileOpenArchive(p.string().c_str(),0,STREAM_FLAG_READ_ONLY,&h);}
  void close(){if(h)SFileCloseArchive(h);h=nullptr;}
  bool has(const string&f)const{return h&&SFileHasFile(h,f.c_str());}
  vector<char> read(const string&f)const{HANDLE q;if(!SFileOpenFileEx(h,f.c_str(),0,&q))throw std::runtime_error("cannot read "+f+" from "+name);
    DWORD hi=0,n=SFileGetFileSize(q,&hi),r=0;vector<char>d(n);bool ok=n==0||SFileReadFile(q,d.data(),n,&r,nullptr);SFileCloseFile(q);if(!ok||r!=n)throw std::runtime_error("cannot read "+f+" from "+name);return d;}
  // The first 148 bytes, enough to see what kind of picture it is
  vector<char> head(const string&f)const{vector<char>d(148);HANDLE q;DWORD r=0;if(!SFileOpenFileEx(h,f.c_str(),0,&q))return{};SFileReadFile(q,d.data(),148,&r,nullptr);SFileCloseFile(q);d.resize(r);return d;}};
// Tables outside the raid visuals that HD mods replace. Server rows that such a mod lacks are
// added to the mod's own table, under their own IDs. `model` is the column that names a creature model.
struct Repair{const char*name;u32 fields;vector<int> text;int model;};
static const vector<Repair> REPAIRS={{"CreatureDisplayInfo",12,{6,7,8},1},{"ItemDisplayInfo",23,rng({{1,5},{14,21}}),-1}};
// Character looks belong to the character models of the mod that brings them, so these are only reported.
// The IDs differ per mod: compare race, gender, kind, style and color instead.
struct Looks{const char*file;u32 fields;vector<int> key;};
static const vector<Looks> LOOKS={{"dbfilesclient\\charsections.dbc",10,{1,2,3,4,5}},{"dbfilesclient\\charhairgeosets.dbc",6,{1,2,3}},{"dbfilesclient\\characterfacialhairstyles.dbc",9,{0,1,2}}};
// Which of the three creature skins a model asks for (texture types 11 to 13 in the model file).
// Returns -1 when the file is not a model of this client version.
static int skinSlots(const vector<char>&d){auto u=[&](size_t o){u32 v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;};
  if(d.size()<0x64||memcmp(d.data(),"MD20",4)||u(4)<256||u(4)>257)return -1;
  u32 n=u(0x5C),o=u(0x60);if(n>64||(uint64_t)o+n*16>d.size())return -1;int m=0;for(u32 i=0;i<n;i++){u32 t=u(o+i*16);if(t>=11&&t<=13)m|=1<<(t-11);}return m;}
// Zones at the feet of a boss, the model of that boss, and the hidden scale the zone was drawn for. Some models enlarge
// everything at their feet (attachment 19), and HD models do that by another amount than the original.
// How much a model enlarges what is at its feet. 0 when we cannot tell.
static float feetScale(const vector<char>&d){auto u=[&](size_t o){u32 v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;};auto h=[&](size_t o){int16_t v=-1;if(o+2<=d.size())memcpy(&v,&d[o],2);return v;};
  if(d.size()<0x150||memcmp(d.data(),"MD20",4)||u(4)<256||u(4)>257)return 0;u32 bones=u(0x34),bo=u(0x38),n=u(0x104),at=u(0x108);if(bones>2000||n>200)return 0;
  for(u32 i=0;i<n;i++){size_t o=size_t(at)+48*i;if(u(o)!=19)continue;float all=1;int b=h(o+4);
    for(int k=0;k<40&&b>=0&&b<(int)bones;k++){size_t q=size_t(bo)+108*b;if(u(q+88)){u32 v=u(u(q+92));float f;memcpy(&f,&v,4);all*=f;}b=h(q+8);}
    return all>.05f&&all<50?all:0;}
  return 0;}
static void resize(vector<char>&d,float by){auto mul=[&](size_t o,int n){for(;n--;o+=4){if(o+4>d.size())return;float f;memcpy(&f,&d[o],4);f*=by;memcpy(&d[o],&f,4);}};
  u32 n,o;memcpy(&n,&d[0x44],4);memcpy(&o,&d[0x48],4);for(u32 i=0;i<n;i++)mul(size_t(o)+48*i,3);mul(0xB4,7);mul(0xD0,7);}
// The same picture at half the size. It is in the file already: a .blp holds the picture in every smaller size too.
static vector<char> smaller(const vector<char>&d){auto u=[&](size_t o){u32 v=0;memcpy(&v,&d[o],4);return v;};if(d.size()<148||memcmp(d.data(),"BLP2",4)||!u(88)||!u(24)||u(24)>d.size()||u(24)<148||u(12)<2||u(16)<2)throw std::runtime_error("a picture in raid-visuals-assets.mpq is damaged");
  vector<char> o(d.begin(),d.begin()+u(20));u32 at=(u32)o.size();auto put=[&](size_t p,u32 v){memcpy(&o[p],&v,4);};put(12,u(12)/2);put(16,u(16)/2);for(int i=0;i<16;i++){u32 from=i<15?u(24+4*i):0,n=i<15?u(88+4*i):0;if(!from)n=0;if(n&&(from>d.size()||n>d.size()-from))throw std::runtime_error("a picture in raid-visuals-assets.mpq is damaged");put(20+4*i,n?at:0);put(84+4*i,n);if(n){o.insert(o.end(),d.begin()+from,d.begin()+from+n);at+=n;}}return o;}
// Looks files up the way the game does: the last archive that has the file wins.
struct Files{vector<const Mpq*> all;std::map<string,int> slots;std::map<string,bool> seen,modded;std::map<string,int> optional;
  bool has(const string&f){auto i=seen.find(f);if(i!=seen.end())return i->second;bool b=false;for(auto*m:all)if(m->has(f)){b=true;break;}return seen[f]=b;}
  static string m2(string p){size_t d=p.rfind('.');if(d!=string::npos)p.resize(d);return p+".m2";}
  // -2: no such file, -1: unknown kind of model, otherwise the skins it asks for
  int model(const string&path){string f=low(m2(path));auto i=slots.find(f);if(i!=slots.end())return i->second;int r=-2;for(size_t k=all.size();k-->0;)if(all[k]->has(f)){try{r=skinSlots(all[k]->read(f));}catch(...){r=-1;}modded[f]=all[k]->letter;break;}return slots[f]=r;}
  bool skin(const string&path,const string&n){string dir=path.substr(0,path.rfind('\\')+1);return !n.empty()&&(has(dir+n+".blp")||has(dir+n));}
  // A mod's own model may list a second or third skin that the mod never fills in, for a part that stays
  // hidden. When most creatures with that model leave it out, it is not a fault. The first skin always counts.
  void learn(const Dbc&d,const std::function<string(const vector<u32>&)>&path){std::map<string,std::array<int,4>> c;
    for(auto&r:d.rows){if(r[3])continue;string p=path(r);if(p.empty()||model(p)<=0||!modded[low(m2(p))])continue;auto&x=c[low(m2(p))];x[3]++;for(int i=1;i<3;i++)x[i]+=!skin(p,d.text(r[6+i]));}
    for(auto&x:c)for(int i=1;i<3;i++)if(x.second[i]*2>x.second[3])optional[x.first]|=1<<i;}
  // What is wrong with a creature look: empty when it shows properly, or when we cannot tell.
  string wrong(const string&path,const string*skins){int m=model(path);if(m==-2)return "no model file "+m2(path);if(m<0)return "";
    string dir=path.substr(0,path.rfind('\\')+1);m&=~optional[low(m2(path))];for(int i=0;i<3;i++)if(m&(1<<i)){if(skins[i].empty())return "the model asks for skin "+std::to_string(i+1)+" and none is set";if(!skin(path,skins[i]))return "no skin file "+dir+skins[i]+".blp";}return "";}
};
// Creatures the server added with footprint picture 0. That picture does not exist, so the game draws a
// large blank shape in snow and sand. The entry is only changed while it still says 0.
struct Print{u32 model,picture;float length,width;};
static const u32 CLAW=5,PAW=7;
static const vector<Print> PRINTS={{9662,CLAW,18,12},{9663,PAW,18,12},{9664,PAW,18,12},{9665,PAW,9,6},{9666,PAW,9,6},{9667,PAW,9,6}};
static string dbcPath(const string&t){return "DBFilesClient\\"+t+".dbc";}

// Adds the rows of `from` whose IDs `to` lacks. Existing rows are never touched.
static vector<u32> fill(Dbc&to,const Dbc&from,const Table&t){vector<u32> added;if(to.fields!=from.fields)throw std::runtime_error(string(t.name)+": two versions have different layouts");
  for(auto&r:from.rows)if(!to.id.count(r[0])){auto n=r;for(int c:t.text)n[c]=to.add(from.text(r[c]));to.push(n);added.push_back(r[0]);}return added;}

struct Edit{char op;string table;long long key;vector<std::pair<int,u32>> num;vector<std::pair<int,string>> txt;};
static vector<Edit> parseEdits(const vector<char>&d){vector<Edit>out;std::istringstream in(string(d.begin(),d.end()));string l;
  while(std::getline(in,l)){if(!l.empty()&&l.back()=='\r')l.pop_back();if(l.empty()||l[0]=='#')continue;vector<string>p;std::istringstream s(l);string x;while(std::getline(s,x,'\t'))p.push_back(x);
    Edit e;e.op=p.at(0)[0];e.table=low(p.at(1));e.key=std::stoll(p.at(2));
    for(size_t i=3;i<p.size();i++){size_t k=p[i].find_first_of("=:");int c=std::stoi(p[i].substr(0,k));if(p[i][k]=='=')e.num.push_back({c,(u32)std::stoul(p[i].substr(k+1))});else e.txt.push_back({c,p[i].substr(k+1)});}
    out.push_back(e);}return out;}

fs::path findData(fs::path p){for(;;){for(auto q:{p/"Data",p}){std::error_code e;if(fs::exists(q/"patch.MPQ",e)&&fs::exists(q/"dbc.MPQ",e))return q;}if(!p.has_parent_path()||p==p.parent_path())return{};p=p.parent_path();}}

// The version Windows shows for WoW.exe, such as 1.12.1.5875. Empty if there is no WoW.exe or no version in it.
static string clientVersion(const fs::path&root,int&major,int&minor){std::error_code ec;fs::path exe;for(auto&e:fs::directory_iterator(root,ec))if(low(e.path().filename().string())=="wow.exe")exe=e.path();if(exe.empty())return "";
  std::ifstream in(exe,std::ios::binary);string b((std::istreambuf_iterator<char>(in)),{});size_t at=b.find(string("\xbd\x04\xef\xfe\x00\x00\x01\x00",8));if(at==string::npos||at+16>b.size())return "";
  u32 hi,lo;memcpy(&hi,&b[at+8],4);memcpy(&lo,&b[at+12],4);major=hi>>16;minor=hi&65535;if(!hi)return "";return std::to_string(major)+"."+std::to_string(minor)+"."+std::to_string(lo>>16)+"."+std::to_string(lo&65535);}

// Is this patch-O made by this program? Then it can make it again. The breath strip is in every patch since 1.2.0.
static bool isOurs(const fs::path&p){Mpq m;if(!m.open(p))return false;bool y=m.has("patch-O.txt")||m.has("Spells\\BreathStrip.m2");m.close();return y;}
// Puts the previous patch-O back. The current one is kept too, under another name.
static int goBack(const fs::path&data){
  fs::path now=data/"patch-O.mpq",dir=data.parent_path()/"Raid visuals backup",last;std::error_code ec;
  for(auto&e:fs::directory_iterator(data))if(low(e.path().filename().string())=="patch-o.mpq")now=e.path();
  if(fs::exists(dir))for(auto&e:fs::directory_iterator(dir)){string n=e.path().filename().string();if(n.rfind("patch-O 2",0)==0&&n.size()>4&&low(n.substr(n.size()-4))==".mpq"&&(last.empty()||n>last.filename().string()))last=e.path();}
  if(last.empty()&&!fs::exists(now)){say("There is no patch-O and no backup, so there is nothing to undo.");return 0;}
  fs::create_directories(dir);char ts[32];time_t n=time(nullptr);strftime(ts,sizeof ts,"%Y-%m-%d %H%M%S",localtime(&n));fs::path kept=dir/(string("undone patch-O ")+ts+".mpq");bool had=fs::exists(now);
  if(had){fs::rename(now,kept,ec);if(ec)throw std::runtime_error("cannot move patch-O.mpq. Close the game and try again.");say("Your current patch-O is saved as: %s",kept.string().c_str());}
  if(last.empty()){say("\nDone. There was no older patch-O, so you have none now.");return 0;}
  fs::rename(last,now,ec);if(ec){std::error_code e2;if(had)fs::rename(kept,now,e2);throw std::runtime_error("cannot put the old patch back. Nothing was changed.");}
  say("\nDone. This one is back in place: %s",last.filename().string().c_str());outcome.undone=last.filename().string();if(had&&isOurs(kept)&&fs::remove(kept,ec))say("The patch you had is removed. Patch again to make it again.");return 0;}

// Two backups are enough: the last patch, for the undo, and the first one that is not from this program.
static void tidyBackups(const fs::path&dir){std::error_code ec;auto when=[](const fs::path&p){string n=p.filename().string();return n.size()<21?n:n.substr(n.size()-21);};vector<fs::path> v;for(auto&e:fs::directory_iterator(dir,ec)){string n=e.path().filename().string();if((n.rfind("patch-O 2",0)==0||n.rfind("undone patch-O 2",0)==0)&&n.size()>24&&low(n.substr(n.size()-4))==".mpq")v.push_back(e.path());}
  std::sort(v.begin(),v.end(),[&](const fs::path&a,const fs::path&b){return when(a)<when(b);});fs::path first,last;for(auto&p:v){if(p.filename().string()[0]=='p')last=p;if(first.empty()&&!isOurs(p))first=p;}
  int n=0;for(auto&p:v)if(p!=first&&p!=last&&fs::remove(p,ec))n++;if(n)say("Older backups removed: %d. The last one stays, and the first one from before this program.",n);}

bool usesLargePictures(const fs::path&home){bool on=false;std::error_code e;
    for(const char*n:{"dlls.txt","dlls_local.txt"}){std::ifstream in(home/n);string l;while(std::getline(in,l)){size_t p=l.find_first_not_of(" \t\"\xEF\xBB\xBF");if(p==string::npos||l[p]=='#')continue;l=l.substr(p,l.find_last_not_of(" \t\r\"")-p+1);
      size_t c=l.find_last_of("\\/");if(low(c==string::npos?l:l.substr(c+1))!="vanillahelpers.dll")continue;std::replace(l.begin(),l.end(),'\\','/');on|=fs::is_regular_file(home/l,e);}}
  return on;}

// "Same size on every race" (experimental). A zone on a player hangs on a point at the feet. The model of a gnome makes that point
// half as large, and a tauren is larger as a whole. This turns that around on the point alone, so the player looks the same.
static bool setFeet(vector<char>&d,float by){auto u=[&](size_t o){u32 v=0;if(o+4<=d.size())memcpy(&v,&d[o],4);return v;};auto h=[&](size_t o){int16_t v=-1;if(o+2<=d.size())memcpy(&v,&d[o],2);return v;};auto put=[&](size_t o,u32 v){memcpy(&d[o],&v,4);};
  u32 bones=u(0x34),bo=u(0x38),n=u(0x104),at=u(0x108),nv=u(0x44),vo=u(0x48);int b=-1;for(u32 i=0;i<n;i++)if(u(size_t(at)+48*i)==19)b=h(size_t(at)+48*i+4);
  if(b<0||b>=(int)bones||size_t(bo)+108*size_t(bones)>d.size()||size_t(vo)+48*size_t(nv)>d.size())return false;
  // Only when nothing else hangs on that point: no other bone, no other attachment and no part of the body.
  for(u32 i=0;i<bones;i++)if(h(size_t(bo)+108*i+8)==b)return false;
  for(u32 i=0;i<n;i++)if(u(size_t(at)+48*i)!=19&&h(size_t(at)+48*i+4)==b)return false;
  for(u32 i=0;i<nv;i++)for(int k=0;k<4;k++)if(d[size_t(vo)+48*i+12+k]&&(unsigned char)d[size_t(vo)+48*i+16+k]==b)return false;
  size_t q=size_t(bo)+108*b,s=q+68;u32 keys=u(s+20),values=u(s+24);
  if(keys>1)return false;
  if(keys==1){if(size_t(values)+12>d.size())return false;for(int k=0;k<3;k++){float f;memcpy(&f,&d[values+4*k],4);f*=by;memcpy(&d[values+4*k],&f,4);}return true;}
  while(d.size()%16)d.push_back(0);u32 t=(u32)d.size();d.resize(t+32,0);for(int k=0;k<3;k++)memcpy(&d[t+16+4*k],&by,4);
  put(s,0xFFFF0000u);put(s+4,0);put(s+8,0);put(s+12,1);put(s+16,t);put(s+20,1);put(s+24,t+16);put(q+4,u(q+4)|512);return true;}
static void evenOut(Files&files,const vector<Mpq>&under,const vector<Mpq>&over,const Dbc&srvModels,const Dbc&models,std::map<string,vector<char>>&result){
  auto table=[&](const char*n)->Dbc{string f=dbcPath(n);if(result.count(f))return Dbc::parse(result[f],f);const Mpq*m=nullptr;for(auto&x:under)if(x.has(f))m=&x;for(auto&x:over)if(x.has(f))m=&x;if(!m)return Dbc();return Dbc::parse(m->read(f),m->name+": "+n);};
  Dbc races=table("ChrRaces"),looks=table("CreatureDisplayInfo");const Dbc&use=models.rows.empty()?srvModels:models;if(races.fields<6||looks.fields!=12||use.fields!=16){warn("Same size on every race: skipped, because a list has an unknown layout");return;}
  auto real=[](u32 v){float f;memcpy(&f,&v,4);return f;};std::set<u32> ids;for(auto&r:races.rows)if(r[0]<=10){ids.insert(r[4]);ids.insert(r[5]);}
  for(u32 x:{892,8571,2281,2289,15374,15375})ids.insert(x);        // the druid forms: cat, bear and moonkin
  std::map<string,float> all;for(u32 id:ids){auto i=looks.id.find(id);if(i==looks.id.end())continue;auto&r=looks.rows[i->second];auto m=use.id.find(r[1]);if(m==use.id.end())continue;auto&w=use.rows[m->second];float s=real(r[4])*real(w[4]);if(s>.05f&&s<20)all.emplace(low(Files::m2(use.text(w[2]))),s);}
  int done=0;for(auto&x:all){const Mpq*from=nullptr;for(size_t k=files.all.size();k-->0;)if(files.all[k]->has(x.first)){from=files.all[k];break;}if(!from)continue;
    bool late=false;for(auto&m:over)late|=&m==from;vector<char> d=from->read(x.first);float feet=feetScale(d);string name=x.first.substr(x.first.rfind('\\')+1);if(feet<=0){note("     same size: %s has no point at the feet that we know",name.c_str());continue;}
    float now=feet*x.second;if(std::abs(now-1)<.02f)continue;if(late){warn("Same size: %s is in %s, which loads after patch-O, so it stays as it is",name.c_str(),from->name.c_str());continue;}
    if(!setFeet(d,1/now)||std::abs(feetScale(d)*x.second-1)>.01f){warn("Same size: %s stays as it is, because more hangs on the point at its feet",name.c_str());continue;}
    result[x.first]=d;done++;note("     same size: %s was %.2f times the real size",name.c_str(),now);}
  say("Same size on every race (experimental): %d player models changed",done);}

const vector<Class>&classes(){static const Caster hearth{"hearthstone","Hearthstone","炉石",{8690},36,220,1};static const vector<Class> all={
  {"druid","Druid","德鲁伊",{{"thorns","Thorns","荆棘术",{467,782,1075,8914,9756,9910},895,201,4},{"mark","Mark of the Wild","野性印记",{1126,5232,5234,6756,8907,9884,9885},895,212,4},{"touch","Healing Touch","治疗之触",{5185,5186,5187,5188,5189,6778,8903,9758,9888,9889,25297},100,58,1},hearth}},
  {"hunter","Hunter","猎人",{{"monkey","Aspect of the Monkey","灵猴守护",{13163},895,3140,4},{"hawk","Aspect of the Hawk","雄鹰守护",{13165,14318,14319,14320,14321,14322,25296},895,3161,4},{"rapid","Rapid Fire","急速射击",{3045},895,3301,4},hearth}},
  {"mage","Mage","法师",{{"intellect","Arcane Intellect","奥术智慧",{1459,1460,1461,10156,10157},895,158,4},{"armor","Frost and Ice Armor","霜甲术和冰甲术",{168,7300,7301,7302,7320,10219,10220},895,124,4},{"water","Conjure Water","造水术",{5504,5505,5506,6127,10138,10139,10140},403,564,1},hearth}},
  {"paladin","Paladin","圣骑士",{{"might","Blessing of Might","力量祝福",{19740,19834,19835,19836,19837,19838,25291},895,152,4},{"fury","Righteous Fury","正义之怒",{25780},895,298,4},{"light","Holy Light","圣光术",{635,639,647,1026,3472,10328,10329,25292},99,2936,1},hearth}},
  {"priest","Priest","牧师",{{"fortitude","Power Word: Fortitude","真言术：韧",{1243,1244,1245,2791,10937,10938},895,278,4},{"inner","Inner Fire","心灵之火",{588,602,1006,7128,10951,10952},895,211,4},{"heal","Lesser Heal and Heal","次级治疗术和治疗术",{2050,2052,2053,2054,2055,6063,6064},99,285,1},hearth}},
  {"rogue","Rogue","盗贼",{{"evasion","Evasion","闪避",{5277},895,72,4},{"sprint","Sprint","疾跑",{2983,8696,11305},895,6,4},{"stealth","Stealth","潜行",{1784,1785,1786,1787},895,184,4},hearth}},
  {"shaman","Shaman","萨满祭司",{{"shield","Lightning Shield","闪电之盾",{324,325,905,945,8134,10431,10432},895,37,4},{"wave","Healing Wave","治疗波",{331,332,547,913,939,959,8005,10395,10396,25357},100,58,1},{"recall","Astral Recall","星界传送",{556},36,220,1},hearth}},
  {"warlock","Warlock","术士",{{"demon","Demon Skin and Armor","恶魔皮肤和护甲",{687,696,706,1086,11733,11734,11735},895,130,4},{"breath","Unending Breath","魔息术",{5697},895,352,4},{"imp","Summon Imp","召唤小鬼",{688},137,4043,1},hearth}},
  {"warrior","Warrior","战士",{{"shout","Battle Shout","战斗怒吼",{5242,6192,6673,11549,11550,11551,25289},895,246,4},{"block","Shield Block","盾牌格挡",{2565},895,3442,4},{"rage","Berserker Rage","狂暴之怒",{18499},895,47,4},hearth}}};return all;}
vector<Pack> testPacks(const fs::path&home){vector<Pack> out;std::error_code ec;for(auto&e:fs::directory_iterator(home/"tests",ec)){if(low(e.path().extension().string())!=".mpq")continue;Mpq m;if(!m.open(e.path()))continue;Pack p;p.file=e.path();p.title=e.path().stem().string();
    try{auto d=m.read("test.txt");std::istringstream in(string(d.begin(),d.end()));string l;auto trim=[](string x){size_t a=x.find_first_not_of(" \t\r\xef\xbb\xbf");return a==string::npos?string():x.substr(a,x.find_last_not_of(" \t\r")-a+1);};
      while(std::getline(in,l)){l=trim(l);if(l.empty()||l[0]=='#')continue;size_t k=l.find('|');if(k==string::npos){p.title=l;continue;}Design x{trim(l.substr(0,k)),trim(l.substr(k+1))};if(!x.name.empty()&&m.has(x.model))p.designs.push_back(x);}}catch(...){}
    m.close();if(!p.designs.empty())out.push_back(p);}
  std::sort(out.begin(),out.end(),[](const Pack&a,const Pack&b){return a.title<b.title;});return out;}
// `extra` gets the copies for test mode, such as a strip that shows at once: the name in the patch and in the assets
static void addTest(vector<Edit>&edits,const Options&o,const Mpq&assets,std::map<string,string>&extra){const string N="spellvisualeffectname.dbc",K="spellvisualkit.dbc",V="spellvisual.dbc";const u32 one=0x3F800000;u32 n=0;std::set<string> had;
  for(auto&t:o.test){const Caster*c=nullptr;for(auto&g:classes())for(auto&x:g.casters)if(t.caster==x.id)c=&x;const Warning*w=findWarning(t.zone);string model=t.pack.empty()?w?w->model:string():t.model;if(!c||model.empty()||n>9||!had.insert(t.caster).second)continue;if(t.pack.empty()&&assets.has("Test\\"+model)){string to="Spells\\Test"+model.substr(model.rfind('\\')+1);extra[to]="Test\\"+model;model=to;}u32 e=5030+n,k=9310+n;n++;
    edits.push_back({'I',N,(long long)e,{{3,0},{4,one}},{{1,"Test"},{2,model}}});
    if(c->part==4)edits.push_back({'C',K,(long long)c->kit,{{0,k},{5,e},{4,~0u},{13,0}},{}});else edits.push_back({'C',K,(long long)c->kit,{{0,k},{5,e}},{}});
    edits.push_back({'C',V,(long long)c->visual,{{0,k},{c->part,k}},{}});
    // The spell says in the game what it shows: in front of its own text (from column 138), and of the text of its buff (from 147). One column for each language.
    string name=t.title;if(name.empty())for(auto&r:list_.raids)for(auto&q:r.rows)if(name.empty()&&q.id==t.zone)name=q.boss.en+", "+q.spell.en;if(name.empty())name=t.zone;for(auto&ch:name)if(ch=='$'||ch=='|')ch=' ';
    vector<std::pair<int,string>> says;for(int i=0;i<8;i++)for(int from:{138,147})says.push_back({from+i,"\x01|cff7fd4ffTEST: "+name+"|r\n\n"});
    for(u32 x:c->spells)edits.push_back({'U',"spell.dbc",(long long)x,{{115,k}},says});say("Test mode: %s shows %s (%s)",c->name,name.c_str(),model.c_str());}}

int rebuild(const Options&o){
  const fs::path exe=o.home;const bool check=o.check,chickens=o.chickens,visuals=o.visuals||!o.test.empty();g_warnings=0;outcome=Outcome();
  say("Raid visuals rebuild %s for WoW 1.12.1 (own and moving zone designs, based on raid visuals 1.4.18 by MarcelineVQ)\n",VERSION);
  fs::path data=findData(o.game);if(data.empty())throw std::runtime_error("no 1.12.1 game folder found. This tool does not work with newer game versions, such as 1.14.2.");
  g_root=data.parent_path().string();
  say("Game data: %s\n",data.string().c_str());
  if(o.undo)return goBack(data);
  int major=0,minor=0;string ver=clientVersion(data.parent_path(),major,minor);
  if(ver.empty())say("Game version: unknown, because there is no readable WoW.exe in the game folder. This tool is for 1.12.1 only.");
  else if(major!=1||minor!=12)throw std::runtime_error("your WoW.exe is version "+ver+". This tool only works with 1.12.1.");
  else say("Game version: %s",ver.c_str());
  say("Raid visuals: %s. Chicken mounts: %s. Fixes for HD mods: yes, if you have them.\n",visuals?"yes":"no",chickens?"yes":"no");

  // The client loads dbc.MPQ, patch.MPQ, then patch-?.MPQ (one character), later names winning.
  vector<std::pair<int,fs::path>> list;fs::path target=data/"patch-O.mpq";bool haveO=false;
  for(auto&e:fs::directory_iterator(data)){string n=low(e.path().filename().string());if(n=="dbc.mpq")list.push_back({0,e.path()});else if(n=="patch.mpq")list.push_back({1,e.path()});
    else if(n.size()==11&&n.substr(0,6)=="patch-"&&n.substr(7)==".mpq"){if(n[6]=='o'){haveO=true;target=e.path();}else list.push_back({(unsigned char)n[6]+2,e.path()});}
    else if(n.rfind("patch-",0)==0&&n.size()>4&&n.substr(n.size()-4)==".mpq")say("Note: the game ignores %s (only one character is allowed after \"patch-\").",e.path().filename().string().c_str());}
  std::sort(list.begin(),list.end());const int O='o'+2;
  vector<Mpq> under,over;Mpq old,assets;struct Closer{vector<Mpq>&a,&b;Mpq&c,&d;~Closer(){for(auto&m:a)m.close();for(auto&m:b)m.close();c.close();d.close();}}closer{under,over,old,assets};
  for(auto&p:list){Mpq m;if(!m.open(p.second))throw std::runtime_error("Cannot open "+p.second.string()+". Close the game and any MPQ editor, then try again.");m.letter=p.first>'9'+2;(p.first<O?under:over).push_back(m);}
  if(haveO&&!old.open(target))throw std::runtime_error("Cannot open your current patch-O.mpq. Close the game and any MPQ editor, then try again.");
  fs::path ap=exe/"raid-visuals-assets.mpq";if(!assets.open(ap))throw std::runtime_error("raid-visuals-assets.mpq is missing. Unzip the whole folder first.");
  auto edits=parseEdits(assets.read("edits.txt"));if(!visuals)edits.clear();
  std::map<string,string> testModels;
  vector<string> spare;                                   // files that do not go into the patch
  for(const char*f:{"version.txt","visuals.txt"})if(assets.has(f))spare.push_back(f);
  if(!assets.has("visuals.txt")||!readVisuals(assets.read("visuals.txt")))throw std::runtime_error("raid-visuals-assets.mpq does not fit this program. Unzip the whole folder again.");
  if(visuals){std::set<long long> silent;string names;for(auto&w:list_.zones)if(o.off.count(w.id)){names+=(names.empty()?"":", ")+string(w.id);for(u32 x:w.spells)silent.insert(x);if(isObject(w)&&assets.has(w.model)&&!std::any_of(o.test.begin(),o.test.end(),[&](const Test&t){return t.pack.empty()&&t.zone==w.id;}))spare.push_back(w.model);}
    for(auto&e:edits)if(e.table=="spell.dbc"&&silent.count(e.key)){auto p=list_.plain.find((u32)e.key);if(p==list_.plain.end())continue;for(auto&c:e.num){if(c.first==115)c.second=p->second;if(c.first==37)c.second=0;if(c.first==30)c.second=105;}}if(!names.empty())say("Visuals you turned off: %s",names.c_str());
    say("Moving zones: %s.\n",o.moving?"yes":"no, all of them stand still");addTest(edits,o,assets,testModels);}
  // The copy without movement of a zone that moves, when you want it
  auto zoneModel=[&](const string&f){string x="Still\\"+f;return assets.read(!o.moving&&assets.has(x)?x:f);};

  std::map<string,vector<char>> result;size_t added=0;size_t repaired=0;Dbc models,srvModels,items;
  int now_=0;for(auto&t:TABLES){step(++now_);string f=dbcPath(t.name);const Mpq*base=nullptr,*server=nullptr;
    for(auto&m:under)if(m.has(f)){base=&m;if(!m.letter)server=&m;}
    if(!server)throw std::runtime_error(string("No server version of ")+t.name+" found");
    Dbc srv=Dbc::parse(server->read(f),server->name+": "+t.name);
    Dbc d=base==server?srv:Dbc::parse(base->read(f),base->name+": "+t.name);
    if(d.fields!=t.fields||srv.fields!=t.fields)throw std::runtime_error(string(t.name)+" has an unknown layout; stopping to be safe");
    Dbc prev;bool havePrev=old.has(f);if(havePrev)prev=Dbc::parse(old.read(f),"current patch-O: "+string(t.name));
    vector<u32> hd;if(base!=server)hd=fill(d,srv,t);
    say("%-22s from %-12s %6zu rows",t.name,base->name.c_str(),d.rows.size());
    if(!hd.empty())say("   + %zu rows that %s was missing, taken from %s",hd.size(),base->name.c_str(),server->name.c_str());added+=hd.size();
    if(havePrev){int n=0;vector<u32> back;std::set<string> names;string list;for(auto&r:srv.rows)if(!prev.id.count(r[0])){n++;back.push_back(r[0]);if(t.label>=0){string x=srv.text(r[t.label]);if(!x.empty()&&names.insert(x).second&&names.size()<=60)list+=(list.empty()?"":", ")+x;}}
      if(n){outcome.hidden+=n;say("   + %d server rows your current patch-O was hiding",n);noteIds("restored",back);if(!list.empty())logLine(("     names: "+list+(names.size()>60?" and more":"")).c_str());}}
    std::set<u32> own;int applied=0;
    for(auto&e:edits){if(e.table!=low(t.name)+".dbc")continue;
      vector<u32> r;if(e.op=='I'){r.assign(t.fields,0);if(e.key>=0)r[0]=(u32)e.key;}
      else{auto i=d.id.find((u32)e.key);if(i==d.id.end()){warn("%s %lld no longer exists; that visual is skipped",t.name,e.key);continue;}r=d.rows[i->second];}
      for(auto&c:e.num)r.at(c.first)=c.second;for(auto&c:e.txt){if(c.second[0]!=1){r.at(c.first)=d.add(c.second);continue;}string was=d.text(r.at(c.first));if(!was.empty())r[c.first]=d.add(c.second.substr(1)+was);}      // 1: put it in front of the text, if there is one
      if(e.op=='U')d.rows[d.id[(u32)e.key]]=r;
      else if(d.id.count(r[0])){if(!own.count(r[0]))warn("the server now uses %s %u itself; that visual is skipped",t.name,r[0]);continue;}
      else{own.insert(r[0]);d.push(r);}
      applied++;}
    if(visuals&&t.keepExtras&&havePrev){auto x=fill(d,prev,t);if(!x.empty())say("   + %zu extra %s kept from your current patch-O (HD models or sounds)",x.size(),x.size()==1?"row":"rows");}
    for(auto&r:srv.rows)if(!d.id.count(r[0]))throw std::runtime_error("internal check failed: a server row went missing");
    note("   %d visual %s applied",applied,applied==1?"edit":"edits");if(visuals||!hd.empty())result[f]=d.bytes();if(string(t.name)=="CreatureModelData"){models=d;srvModels=srv;}
    for(auto&m:over)if(m.has(f)){Dbc o=Dbc::parse(m.read(f),m.name);int n=0;for(auto&r:srv.rows)n+=!o.id.count(r[0]);if(n)warn("%s loads after patch-O and replaces this table, so these %d visual edits do nothing. It also hides %d server rows",m.name.c_str(),applied,n);else if(applied)say("   (%s loads later and brings its own version of this list. The game uses that one, without the %d edits above. Nothing to fix.)",m.name.c_str(),applied);}
  }
  step(10);
  // The original models and skins are in archives without tables. Without them nothing could be judged.
  vector<Mpq> game;struct GameCloser{vector<Mpq>&v;~GameCloser(){for(auto&m:v)m.close();}}gameCloser{game};int core=0;
  for(auto&e:fs::directory_iterator(data)){string x=low(e.path().filename().string());for(const char*k:{"model.mpq","texture.mpq","base.mpq","misc.mpq"})if(x==k){Mpq m;if(m.open(e.path())){game.push_back(m);core+=x=="model.mpq"||x=="texture.mpq";}}}
  Files files;for(auto&m:game)files.all.push_back(&m);for(auto&m:under)files.all.push_back(&m);files.all.push_back(&assets);for(auto&m:over)files.all.push_back(&m);
  // Creature and item looks: keep the mod's table and add what the server has and the mod lacks.
  for(auto&t:REPAIRS){string f=dbcPath(t.name);const Mpq*base=nullptr,*server=nullptr;
    for(auto&m:under)if(m.has(f)){base=&m;if(!m.letter)server=&m;}
    if(!server)continue;
    Dbc srv=Dbc::parse(server->read(f),server->name+": "+t.name);
    for(auto&m:over)if(m.has(f)){Dbc o=Dbc::parse(m.read(f),m.name);vector<u32> h;for(auto&r:srv.rows)if(!o.id.count(r[0]))h.push_back(r[0]);
      if(!h.empty()){say("%-22s from %-12s %6zu rows",t.name,m.name.c_str(),o.rows.size());warn("%s hides %zu server rows. It loads after patch-O, so this tool cannot add them",m.name.c_str(),h.size());noteIds("hidden",h);}base=nullptr;}
    if(string(t.name)=="ItemDisplayInfo")items=srv;
    if(!base||base==server)continue;
    Dbc d=Dbc::parse(base->read(f),base->name+": "+t.name);
    if(d.fields!=t.fields||srv.fields!=t.fields){warn("%s in %s has an unknown layout; left alone",t.name,base->name.c_str());continue;}
    Dbc want;want.fields=srv.fields;want.str=srv.str;
    for(auto&r:srv.rows){if(d.id.count(r[0]))continue;
      want.push(r);}
    bool creatures=t.model>=0;if(want.rows.empty()&&!creatures)continue;
    size_t before=d.rows.size();auto n=fill(d,want,Table{t.name,t.fields,t.text,-1,false});
    say("%-22s from %-12s %6zu rows",t.name,base->name.c_str(),d.rows.size());
    if(!n.empty()){say("   + %zu rows that %s was missing, taken from %s",n.size(),base->name.c_str(),server->name.c_str());noteIds("added",n);added+=n.size();result[f]=d.bytes();}
    if(d.rows.size()!=before+n.size())throw std::runtime_error("internal check failed: wrong number of rows");
    if(creatures&&core<2)warn("model.MPQ or texture.MPQ cannot be opened, so creatures with missing skins are not checked");
    if(creatures&&core==2&&!models.rows.empty()){
      // A model row by path. Model IDs only exist inside the game files, so a new one is safe.
      std::map<string,u32> byPath;for(auto&r:models.rows)byPath.emplace(low(models.text(r[2])),r[0]);u32 top=0;for(auto&r:models.rows)top=std::max(top,r[0]);for(auto&r:srvModels.rows)top=std::max(top,r[0]);
      auto path=[](const Dbc&m,u32 id){auto i=m.id.find(id);return i==m.id.end()?string():m.text(m.rows[i->second][2]);};
      auto skins=[](const Dbc&x,const vector<u32>&r,string*o){for(int i=0;i<3;i++)o[i]=x.text(r[6+i]);};
      auto modelFor=[&](u32 serverId){string p=path(srvModels,serverId);if(low(path(models,serverId))==low(p))return serverId;auto i=byPath.find(low(p));if(i!=byPath.end())return i->second;
        auto row=srvModels.rows[srvModels.id[serverId]];row[2]=models.add(p);row[0]=++top;models.push(row);byPath[low(p)]=top;return top;};
      files.learn(d,[&](const vector<u32>&x){return path(models,x[1]);});
      std::set<u32> fresh(n.begin(),n.end());vector<u32> fixed,still;vector<string> why,whyStill;
      for(auto&r:srv.rows){if(r[3])continue;   // characters: their skin is baked elsewhere
        string sp=path(srvModels,r[1]);if(sp.empty())continue;auto&mine=d.rows[d.id[r[0]]];string a[3],b[3];skins(srv,r,a);
        if(fresh.count(r[0])){mine[1]=modelFor(r[1]);string w=files.wrong(sp,a);if(!w.empty()){still.push_back(r[0]);whyStill.push_back(std::to_string(r[0])+": "+w);}continue;}
        if(mine[3])continue;string mp=path(models,mine[1]);skins(d,mine,b);string w=mp.empty()?"no model entry":files.wrong(mp,b);if(w.empty())continue;
        if(!files.wrong(sp,a).empty()||files.model(sp)<0){still.push_back(r[0]);whyStill.push_back(std::to_string(r[0])+": "+w);continue;}
        auto row=r;for(int c:t.text)row[c]=d.add(srv.text(r[c]));row[1]=modelFor(r[1]);mine=row;fixed.push_back(r[0]);why.push_back(std::to_string(r[0])+": "+w);}
      if(!fixed.empty()){say("   + %zu broken creatures of %s replaced by the server's own version",fixed.size(),base->name.c_str());for(auto&x:why)logLine(("     "+x).c_str());repaired+=fixed.size();}
      if(!still.empty()){note("     %zu creatures look incomplete in every version, so there is nothing to restore: %s",still.size(),ranges(still).c_str());}
      if(!fixed.empty()||!n.empty()){result[f]=d.bytes();result[dbcPath("CreatureModelData")]=models.bytes();}
    }
  }
  step(11);
  // Footprints: only for known models, and only when the entry points to a picture that does not exist.
  {const string f="DBFilesClient\\FootprintTextures.dbc";const Mpq*m=nullptr;for(auto&x:under)if(x.has(f))m=&x;for(auto&x:over)if(x.has(f))m=&x;int n=0;
    if(m&&models.fields==16){Dbc pics=Dbc::parse(m->read(f),m->name+": FootprintTextures");
      for(auto&p:PRINTS){auto i=models.id.find(p.model);if(i==models.id.end()||!pics.id.count(p.picture))continue;auto&r=models.rows[i->second];if(r[6]!=0||pics.id.count(0))continue;
        r[6]=p.picture;memcpy(&r[7],&p.length,4);memcpy(&r[8],&p.width,4);note("     footprints set for model %u  %s",p.model,models.text(r[2]).c_str());n++;}
      if(n){say("Footprints: %d creatures without a valid footprint now have one",n);result[dbcPath("CreatureModelData")]=models.bytes();}}}
  // Hair: a character with a style or color that the HD characters do not know is drawn bald. Colors come
  // back from the server. A missing style borrows an existing HD style of the same race and gender, because
  // the HD model has no shape for it. Existing entries are never changed.
  {const string fg=dbcPath("CharHairGeosets"),fs_=dbcPath("CharSections");auto pick=[&](const string&f,const Mpq*&base,const Mpq*&server){bool late=false;for(auto&m:under)if(m.has(f)){base=&m;if(!m.letter)server=&m;}for(auto&m:over)late|=m.has(f);return base&&server&&base!=server&&!late;};
    const Mpq*gb=nullptr,*gs=nullptr,*cb=nullptr,*cs=nullptr;if(pick(fg,gb,gs)&&pick(fs_,cb,cs)){
      Dbc g=Dbc::parse(gb->read(fg),gb->name+": CharHairGeosets"),sg=Dbc::parse(gs->read(fg),gs->name+": CharHairGeosets"),c=Dbc::parse(cb->read(fs_),cb->name+": CharSections"),sc=Dbc::parse(cs->read(fs_),cs->name+": CharSections");
      if(g.fields==6&&sg.fields==6&&c.fields==10&&sc.fields==10){typedef std::array<u32,3> K3;typedef std::array<u32,4> K4;
        std::map<K3,u32> shape;std::map<K4,vector<u32>> mine,theirs;std::map<K3,std::set<u32>> colors;u32 gid=0,cid=0;
        for(auto&r:g.rows){shape[{r[1],r[2],r[3]}]=r[4];gid=std::max(gid,r[0]);}for(auto&r:c.rows){cid=std::max(cid,r[0]);if(r[3]==3)mine[{r[1],r[2],r[4],r[5]}]=r;}
        for(auto&r:sc.rows)if(r[3]==3){theirs[{r[1],r[2],r[4],r[5]}]=r;colors[{r[1],r[2],r[4]}].insert(r[5]);}
        // styles of a race and gender that show real hair and have pictures
        std::map<std::array<u32,2>,vector<u32>> spare;for(auto&r:g.rows)if(r[4]>1&&!r[5]){bool pics=false;for(auto&m:mine)if(m.first[0]==r[1]&&m.first[1]==r[2]&&m.first[2]==r[3]){pics=true;break;}if(pics)spare[{r[1],r[2]}].push_back(r[3]);}
        std::map<K3,u32> stand;std::map<string,string> hairs;std::map<string,std::map<string,vector<u32>>> faces;auto who=[](u32 race,u32 sex){static const char*N[]={"","human","orc","dwarf","night elf","undead","tauren","gnome","troll","goblin","high elf"};return (race<11?string(N[race]):"race "+std::to_string(race))+(sex?" women":" men");};std::map<std::array<u32,2>,size_t> turn;int styles=0,cols=0,bare=0;
        std::map<string,u32> widths;auto width=[&](const string&n)->u32{string f=low(n);auto i=widths.find(f);if(i!=widths.end())return i->second;u32 w=0;for(size_t q=files.all.size();q-->0;)if(files.all[q]->has(f)){try{auto d=files.all[q]->read(f);if(d.size()>20&&!memcmp(d.data(),"BLP2",4))memcpy(&w,&d[12],4);}catch(...){}break;}return widths[f]=w;};
        for(auto&r:sg.rows){K3 k{r[1],r[2],r[3]};if(shape.count(k))continue;auto&v=spare[{r[1],r[2]}];if(v.empty())continue;u32 use=v[turn[{r[1],r[2]}]++%v.size()];
          g.push({++gid,r[1],r[2],r[3],shape[{r[1],r[2],use}],0});stand[k]=use;styles++;hairs[who(r[1],r[2])]+=(hairs[who(r[1],r[2])].empty()?"":", ")+std::to_string(r[3])+" as "+std::to_string(use);}
        for(auto&x:colors){const K3&k=x.first;auto st=stand.find(k);u32 from=st==stand.end()?k[2]:st->second;if(st==stand.end()&&!shape.count(k))continue;
          for(u32 col:x.second){if(mine.count({k[0],k[1],k[2],col}))continue;vector<u32> row;auto a=mine.find({k[0],k[1],from,col});
            if(a!=mine.end())row=a->second;else{auto t=theirs.find({k[0],k[1],from,col});if(t==theirs.end())continue;row=t->second;string pic[3];for(int i=0;i<3;i++)pic[i]=sc.text(row[6+i]);
                // The scalp is painted onto the face. A picture of another size than the mod's own would spoil the
                // whole skin, so then it is left out: the hair covers that spot.
                const vector<u32>*ref=nullptr;for(auto&m:mine)if(m.first[0]==k[0]&&m.first[1]==k[1]&&m.first[2]==from){ref=&m.second;break;}
                for(int i=1;i<3;i++)if(!pic[i].empty()){u32 w=width(pic[i]),want=ref?width(c.text((*ref)[6+i])):0;if(!w||w!=want){pic[i].clear();bare++;}}
                for(int i=0;i<3;i++)row[6+i]=c.add(pic[i]);}
            row[0]=++cid;row[4]=k[2];row[5]=col;
            // The game reads this list in blocks: every race, gender and part must stay together, and every
            // style within it. An entry outside its block makes the game forget the whole block.
            size_t at=0;bool style=false;for(size_t i=0;i<c.rows.size();i++){auto&r=c.rows[i];if(r[1]!=k[0]||r[2]!=k[1]||r[3]!=3)continue;if(r[4]==k[2]){at=i+1;style=true;}else if(!style)at=i+1;}
            if(!at)continue;c.rows.insert(c.rows.begin()+at,row);cols++;}}
        // Skins, faces and underwear for players: only when the mod itself has every picture, but forgot the entry.
        // Colors are numbered without gaps, so an entry is only added when it is the next one in line.
        int looked=0;std::map<string,int> lent;std::set<u32> tried;for(bool again=true;again;){again=false;for(auto&r:sc.rows){if(r[3]!=0&&r[3]!=1&&r[3]!=4)continue;if(r[9]&1||tried.count(r[0]))continue;
            size_t at=0,n=0;std::set<u32> vars;bool have=false;size_t end=0;for(size_t q=0;q<c.rows.size();q++){auto&x=c.rows[q];if(x[1]!=r[1]||x[2]!=r[2]||x[3]!=r[3])continue;end=q+1;vars.insert(x[4]);if(x[4]!=r[4])continue;if(x[9]&1){if(!at)at=q;continue;}n++;at=q+1;have|=x[5]==r[5];}
            if(have||!end){tried.insert(r[0]);continue;}if(r[5]!=n||(!vars.count(r[4])&&r[4]!=vars.size()))continue;if(!vars.count(r[4]))at=end;
            tried.insert(r[0]);bool pics=false,all=true;for(int q=6;q<9;q++){string t=sc.text(r[q]);if(t.empty())continue;pics=true;all&=cb->has(t);}if(!pics)continue;
            // A face the mod has no picture for borrows one of the mod's own faces, in the same skin color.
            const vector<u32>*lend=nullptr;if(!all){if(r[3]!=1||r[4]==0)continue;for(auto&x:c.rows)if(x[1]==r[1]&&x[2]==r[2]&&x[3]==1&&x[4]==0&&x[5]==r[5]&&!(x[9]&1)){lend=&x;break;}if(!lend)continue;}
            vector<u32> row=lend?*lend:r;row[0]=++cid;row[4]=r[4];row[5]=r[5];if(!lend)for(int q=6;q<9;q++)row[q]=c.add(sc.text(r[q]));c.rows.insert(c.rows.begin()+at,row);again=true;if(lend){lent[who(r[1],r[2])+", face "+std::to_string(r[4]+1)+" borrows face "+std::to_string((*lend)[4]+1)]++;continue;}looked++;
            faces[who(r[1],r[2])][r[3]==0?"skin colors":r[3]==1?"faces":"underwear"].push_back(r[3]==1?r[4]*1000+r[5]:r[5]);}}
        // The same check the game does while loading. If it fails there, no character has a skin.
          std::set<std::array<u32,4>> shut;std::set<std::array<u32,3>> blocks;std::array<u32,3> block{~0u,0,0};u32 last=0,count=1;bool order=true;
          for(auto&r:c.rows){std::array<u32,3> b{r[1],r[2],r[3]};if(b!=block){order&=blocks.insert(b).second;block=b;last=r[4];count=1;shut.insert({b[0],b[1],b[2],r[4]});}
            if(r[4]!=last){count++;order&=shut.insert({b[0],b[1],b[2],r[4]}).second;}order&=last<count;last=r[4];}
        if(!order)warn("The hair repair was skipped: the character list of %s has an unusual order.",cb->name.c_str());
        else if(styles||cols||looked||!lent.empty()){for(auto&x:hairs)note("     hairstyles, %s: %s",x.first.c_str(),x.second.c_str());for(auto&x:faces)for(auto&y:x.second)note("     %s, %s: %zu added",y.first.c_str(),x.first.c_str(),y.second.size());say("Hair: %d hairstyles that %s lacks now borrow one of its own, %d style and color entries added",styles,gb->name.c_str(),cols);note("     %d scalp pictures left out, because their size does not fit the HD skin. The hair covers that spot",bare);if(looked)say("Looks: %d skins, faces and underwear that %s has pictures for, but not in its list",looked,cb->name.c_str());for(auto&x:lent)say("Faces: %s, %d skin colors",x.first.c_str(),x.second);
          result[fg]=g.bytes();result[fs_]=c.bytes();}
      }else note("   (hair skipped: unknown layout)");}}
  // Optional: newer mounts that some players find out of place look like the chicken mount of the game itself.
  // Only with --chickens, and only for the mounts in chicken-mounts.txt. Chickens from another mod under patch-O are
  // undone first, so nobody gets them by accident.
  {const string f=dbcPath("CreatureDisplayInfo");const Mpq*late=nullptr,*last=nullptr,*server=nullptr;for(auto&m:over)if(m.has(f))late=&m;for(auto&m:under)if(m.has(f)){last=&m;if(!m.letter)server=&m;}
    auto file=[](const Dbc&t,const vector<u32>&r)->string{auto i=t.id.find(r[1]);if(i==t.id.end())return "";string p=low(t.text(t.rows[i->second][2]));size_t a=p.rfind('\\'),b=p.rfind('.');a=a==string::npos?0:a+1;return p.substr(a,b==string::npos||b<a?string::npos:b-a);};
    if(late){if(chickens)warn("No chickens: %s loads after patch-O and replaces the creature list. Remove that file and run this again.",late->name.c_str());}
    else if(last&&models.fields==16&&srvModels.fields==16){Dbc d=result.count(f)?Dbc::parse(result[f],f):Dbc::parse(last->read(f),last->name+": CreatureDisplayInfo");
      if(d.fields==12){bool changed=false;
        if(server&&last!=server){Dbc sd=Dbc::parse(server->read(f),server->name+": CreatureDisplayInfo");int n=0;
          if(sd.fields==12)for(auto&r:d.rows){auto i=sd.id.find(r[0]);if(i==sd.id.end())continue;auto&o=sd.rows[i->second];if(file(models,r)!="chickenmount"||file(srvModels,o)=="chickenmount"||!models.id.count(o[1]))continue;
            n++;r=o;for(int c=6;c<10;c++)r[c]=d.add(sd.text(o[c]));changed=true;}
          if(n&&!chickens)warn("%s turns %d mount looks into chickens. This run brings the mounts back. Do you want chickens? Turn on Chicken mounts.",last->name.c_str(),n);
          if(n)say("     Do you use Project Reforged? Then %s has to be the one from Project Reforged, not the chicken patch.",last->name.c_str());}
        if(chickens){std::map<string,int> want;std::map<string,string> label;std::map<string,vector<u32>> birds;std::ifstream in(exe/"chicken-mounts.txt");string l;bool group=true;while(std::getline(in,l)){size_t a=l.find_first_not_of(" \t\r\xef\xbb\xbf");if(a==string::npos||l[a]=='#')continue;
            if(l[a]=='['){size_t e=l.rfind(']');std::istringstream word(low(e==string::npos?"":l.substr(e+1)));string w;word>>w;if(w!="on"&&w!="off")warn("chicken-mounts.txt: write ON or OFF behind %s",l.substr(a,e==string::npos?string::npos:e-a+1).c_str());group=w=="on";continue;}
            if(!group&&l[a]!='+')continue;size_t p=l.rfind('|');if(p==string::npos)continue;std::istringstream part(low(l.substr(p+1)));string one;string title=l.substr(a,p-a);title.erase(0,title.find_first_not_of("+ \t"));title.erase(title.find_last_not_of(" \t")+1);while(part>>one){want[one]=0;label[one]=title;}}
          vector<u32> bird;for(auto&r:d.rows)if(bird.empty()&&file(models,r)=="chickenmount")bird=r;int n=0;
          if(want.empty())warn("No chickens: chicken-mounts.txt is missing or has no mount turned on.");else if(bird.empty())warn("No chickens: this game has no chicken mount.");
          else{auto folder=[&](const vector<u32>&r)->string{auto i=models.id.find(r[1]);if(i==models.id.end())return "";string p=low(models.text(models.rows[i->second][2]));size_t a=p.rfind('\\');if(a==string::npos||!a)return "";size_t c=p.rfind('\\',a-1);return p.substr(c==string::npos?0:c+1,a-(c==string::npos?0:c+1));};
            for(auto&r:d.rows){string x=file(models,r);if(x.empty()||x=="chickenmount")continue;auto w=want.find(folder(r)+"\\"+x);if(w==want.end())w=want.find(x);if(w==want.end())w=want.find(x+"#"+std::to_string(r[0]));if(w==want.end())continue;birds[label[w->first]].push_back(r[0]);u32 id=r[0];r=bird;r[0]=id;w->second++;n++;}
            for(auto&b:birds)note("     chicken: %s (%s)",b.first.c_str(),ranges(b.second).c_str());
            for(auto&w:want)if(!w.second)note("     chicken-mounts.txt: no mount called %s in this game",w.first.c_str());
            say("Chickens: %d mount looks are chickens now. To bring the mounts back, turn off Chicken mounts and patch again.",n);outcome.chickens=n;changed|=n>0;}}
        if(changed)result[f]=d.bytes();}}}
  // Login screens: on low Texture Detail, pictures without smaller copies show as colored noise. See picture.h.
  {std::map<string,string> names;std::map<string,int> fixed;for(auto&m:under){if(!m.letter)continue;SFILE_FIND_DATA x;HANDLE q=SFileFindFirstFile(m.h,"Interface\\Glues\\Models\\*.blp",&x,nullptr);if(q){do names.emplace(low(x.cFileName),x.cFileName);while(SFileFindNextFile(q,&x));SFileFindClose(q);}}
    for(auto&n:names){const Mpq*m=nullptr;bool late=false;for(auto&x:under)if(x.has(n.second))m=&x;for(auto&x:over)late|=x.has(n.second);if(!m||!m->letter||late)continue;
      try{if(!picture::lacksCopies(m->head(n.second)))continue;auto d=picture::withCopies(m->read(n.second));if(d.empty())continue;result[n.second]=d;fixed[m->name]++;note("     smaller copies added: %s",n.second.c_str());}catch(std::exception&e){note("   (skipped %s: %s)",n.second.c_str(),e.what());}}
    for(auto&f:fixed)say("Login screens: %d pictures of %s now also work on low Texture Detail",f.second,f.first.c_str());}
  step(12);
  // Every other table that a mod replaces: report only.
  say("\nChecking your other mods...");vector<const Mpq*> all;for(auto&m:under)all.push_back(&m);for(auto&m:over)all.push_back(&m);bool stale=false;
  std::map<string,vector<const Mpq*>> where;for(auto*m:all){SFILE_FIND_DATA fd;HANDLE h=SFileFindFirstFile(m->h,"*.dbc",&fd,nullptr);if(h){do where[low(fd.cFileName)].push_back(m);while(SFileFindNextFile(h,&fd));SFileFindClose(h);}}
  std::set<string> done;for(auto&r:result){bool look=false;for(auto&k:LOOKS)look|=low(r.first)==k.file;if(!look)done.insert(low(r.first));}for(auto&t:REPAIRS)done.insert(low(dbcPath(t.name)));
  std::map<string,int> looks;
  for(auto&w:where){if(done.count(w.first))continue;const Mpq*s=nullptr,*l=nullptr;for(auto*m:w.second)(m->letter?l:s)=m;if(!s||!l)continue;
    try{Dbc a=Dbc::parse(s->read(w.first),s->name),b=Dbc::parse(l->read(w.first),l->name);for(auto&x:result)if(low(x.first)==w.first)b=Dbc::parse(x.second,x.first);const Looks*k=nullptr;for(auto&x:LOOKS)if(w.first==x.file&&a.fields==x.fields&&b.fields==x.fields)k=&x;
      if(k){std::set<vector<u32>> have,gone;auto key=[&](const vector<u32>&r){vector<u32> o;for(int c:k->key)o.push_back(r[c]);return o;};for(auto&r:b.rows)have.insert(key(r));for(auto&r:a.rows)if(!have.count(key(r)))gone.insert(key(r));
        if(!gone.empty()){looks[l->name]+=(int)gone.size();note("     %s lacks %zu looks in %s",l->name.c_str(),gone.size(),w.first.c_str());}continue;}
      vector<u32> h;for(auto&r:a.rows)if(!b.id.count(r[0]))h.push_back(r[0]);
      if(!h.empty()&&w.first=="dbfilesclient\\helmetgeosetvisdata.dbc"&&items.fields==23){std::set<u32> used;for(auto&r:items.rows){used.insert(r[12]);used.insert(r[13]);}bool any=false;for(u32 x:h)any|=used.count(x)>0;
        if(!any){note("     %s lacks %zu rows in %s. No item uses them, so nothing is missing.",l->name.c_str(),h.size(),w.first.c_str());continue;}}
      if(!h.empty()){stale=true;warn("%s hides %zu server rows in %s",l->name.c_str(),h.size(),w.first.c_str());noteIds("hidden",h);}}catch(std::exception&e){note("   (skipped %s: %s)",w.first.c_str(),e.what());}}
  for(auto&x:looks)say("   (%s lacks %d newer looks for characters, mostly beards and other facial hair. The tool does not add those.)",x.first.c_str(),x.second);
  if(!stale)say("   None of them hides anything else from your server.");
  // The zones of this project come in two sizes. The normal game takes pictures up to 512 wide, VanillaHelpers raises that to 1024.
  vector<string> large;if(visuals){SFILE_FIND_DATA x;HANDLE q=SFileFindFirstFile(assets.h,"Spells1024\\*",&x,nullptr);if(q){do large.push_back(x.cFileName);while(SFileFindNextFile(q,&x));SFileFindClose(q);}
    // Active when a loader's list names it and the file is there. The list may give a full path; # switches a line off.
    bool on=usesLargePictures(data.parent_path());
    for(auto&f:large)result["Spells"+f.substr(10)]=on?assets.read(f):smaller(assets.read(f));
    // A test file brings its own models and pictures. Where it has a file of the same name, that one counts.
    std::set<fs::path> packs;for(auto&t:o.test)if(!t.pack.empty())packs.insert(t.pack);
    for(auto&p:packs){Mpq m;if(!m.open(p))throw std::runtime_error("cannot open the test file "+p.filename().string());vector<string> names;SFILE_FIND_DATA x;HANDLE q=SFileFindFirstFile(m.h,"*",&x,nullptr);if(q){do names.push_back(x.cFileName);while(SFileFindNextFile(q,&x));SFileFindClose(q);}
      try{for(auto&f:names){string l=low(f);if(l.empty()||l[0]=='('||l=="test.txt"||l.rfind("spells1024\\",0)==0)continue;if(l.size()<4||(l.substr(l.size()-3)!=".m2"&&l.substr(l.size()-4)!=".blp"))continue;result[f]=m.read(f);}
        if(on)for(auto&f:names)if(low(f).rfind("spells1024\\",0)==0)result["Spells"+f.substr(10)]=m.read(f);}catch(...){m.close();throw;}m.close();}
    say("Danger zones of this project: %s",on?"sharp pictures, because you use VanillaHelpers.":"normal pictures.");
    if(!o.moving){SFILE_FIND_DATA y;HANDLE k=SFileFindFirstFile(assets.h,"Still\\*",&y,nullptr);if(k){do{string f=string(y.cFileName).substr(6);if(std::find(spare.begin(),spare.end(),f)==spare.end())result[f]=assets.read(y.cFileName);}while(SFileFindNextFile(k,&y));SFileFindClose(k);}}
    for(auto&z:list_.feet){const string&f=z.file,&m=z.boss;float now=0;for(size_t q=files.all.size();q-->0;)if(files.all[q]->has(m)){try{now=feetScale(files.all[q]->read(m));}catch(...){}break;}
      if(now<=0||std::abs(now/z.drawn-1)<.02f)continue;auto d=zoneModel(f);if(d.size()<0x100)continue;resize(d,z.drawn/now);result[f]=d;char x[200];snprintf(x,sizeof x,"     %s fitted to your model of the boss: %s enlarges it %.2f times, not %.2f",f.c_str(),m.c_str(),now,z.drawn);logLine(x);}}
  if(visuals)for(const char*w:{"Still\\*","Test\\*"}){SFILE_FIND_DATA y;HANDLE k=SFileFindFirstFile(assets.h,w,&y,nullptr);if(k){do spare.push_back(y.cFileName);while(SFileFindNextFile(k,&y));SFileFindClose(k);}}
  for(auto&t:testModels)result[t.first]=assets.read(t.second);
  if(visuals&&o.sameSize)evenOut(files,under,over,srvModels,models,result);
  outcome.added=added;outcome.repaired=repaired;outcome.warnings=g_warnings;
  if(check){say("\nCheck only: nothing was changed.");return 0;}
  step(13);

  fs::path tmp=data/"patch-O.rebuild.tmp";std::error_code ec;fs::remove(tmp,ec);
  // The assets are packed tighter than the game can read, so everything is packed again for the game.
  vector<string> plain;if(visuals){std::set<string> no{"edits.txt"};for(auto&f:large)no.insert(low(f));for(auto&f:spare)no.insert(low(f));for(auto&r:result)no.insert(low(r.first));SFILE_FIND_DATA y;HANDLE k=SFileFindFirstFile(assets.h,"*",&y,nullptr);if(k){do if(y.cFileName[0]!='('&&!no.count(low(y.cFileName)))plain.push_back(y.cFileName);while(SFileFindNextFile(k,&y));SFileFindClose(k);}}
  {const string x=string("Made by Raid visuals rebuild ")+VERSION+(visuals?".\r\n":", without the raid visuals.\r\n");result["patch-O.txt"]=vector<char>(x.begin(),x.end());}
  try{HANDLE h;if(!SFileCreateArchive(tmp.string().c_str(),MPQ_CREATE_LISTFILE|MPQ_CREATE_ATTRIBUTES|MPQ_CREATE_ARCHIVE_V1,(DWORD)(plain.size()+result.size()+16),&h))throw std::runtime_error("cannot write the new patch");
    bool ok=true;auto put=[&](const string&f,const vector<char>&d){HANDLE q;ok=ok&&SFileCreateFile(h,f.c_str(),0,(DWORD)d.size(),0,MPQ_FILE_COMPRESS|MPQ_FILE_REPLACEEXISTING,&q);if(!ok)return;ok=SFileWriteFile(q,d.data(),(DWORD)d.size(),MPQ_COMPRESSION_ZLIB);ok=SFileFinishFile(q)&&ok;};
    try{for(auto&f:plain)if(ok)put(f,assets.read(f));for(auto&r:result)if(ok)put(r.first,r.second);}catch(...){SFileCloseArchive(h);throw;}
    ok=SFileCloseArchive(h)&&ok;if(!ok)throw std::runtime_error("writing the new patch failed (is the disk full?)");
    Mpq v;if(!v.open(tmp))throw std::runtime_error("the new patch cannot be read back");bool same=true;try{for(auto&f:plain)same=same&&v.read(f)==assets.read(f);for(auto&r:result)same=same&&v.read(r.first)==r.second;}catch(...){same=false;}v.close();if(!same)throw std::runtime_error("the new patch failed its check");
    old.close();
    if(haveO){fs::path bd=data.parent_path()/"Raid visuals backup";fs::create_directories(bd);char ts[32];time_t n=time(nullptr);strftime(ts,sizeof ts,"%Y-%m-%d %H%M%S",localtime(&n));fs::path b=bd/(string("patch-O ")+ts+".mpq");
      fs::rename(target,b,ec);if(ec)throw std::runtime_error("cannot replace patch-O.mpq. Close the game and try again.");outcome.saved=true;say("\nOld patch saved as: %s",b.string().c_str());
      fs::rename(tmp,target,ec);if(ec){std::error_code e2;fs::rename(b,target,e2);throw std::runtime_error("cannot put the new patch in place; your old one was put back");}}
    else fs::rename(tmp,target);
  }catch(...){fs::remove(tmp,ec);throw;}
  tidyBackups(data.parent_path()/"Raid visuals backup");
  say("\nDone. New %s is in place.",target.filename().string().c_str());say("Added %zu server rows that your mods lack, repaired %zu broken creatures, %d warning(s).",added,repaired,g_warnings);say("\nThis patch-O only fits this game folder. Share the zip with friends, not this file.");return 0;}

// Without the window: from a command prompt, or on Linux.
int commandLine(int argc,char**argv){int r=1;Options o;o.home=fs::absolute(argv[0]).parent_path();
#ifdef _WIN32
  {char b[MAX_PATH];if(GetModuleFileNameA(nullptr,b,MAX_PATH))o.home=fs::path(b).parent_path();}
#endif
  o.game=o.home;auto list=[](const string&x){vector<string> v;std::istringstream in(x);string w;while(std::getline(in,w,','))v.push_back(w);return v;};
  for(int i=1;i<argc;i++){string a=argv[i];if(a=="--check")o.check=true;else if(a=="--chickens")o.chickens=true;else if(a=="--no-visuals")o.visuals=false;else if(a=="--undo")o.undo=true;else if(a=="--still")o.moving=false;else if(a=="--same-size")o.sameSize=true;
    else if(a.rfind("--off=",0)==0){for(auto&w:list(a.substr(6)))o.off.insert(w);}else if(a.rfind("--test=",0)==0){for(auto&w:list(a.substr(7))){size_t k=w.find(':');if(k!=string::npos)o.test.push_back({w.substr(0,k),w.substr(k+1),{},"",""});}}else if(a=="--test-files"){for(auto&p:testPacks(o.home))for(auto&d:p.designs)printf("%s: %s (%s)\n",p.title.c_str(),d.name.c_str(),d.model.c_str());return 0;}else if(a.rfind("--",0)==0){fprintf(stderr,"Unknown option %s\n",a.c_str());return 1;}else o.game=fs::absolute(a);}
  openLog(o.home);try{r=rebuild(o);}catch(std::exception&e){say("\nSTOPPED: %s\nYour current patch-O.mpq was not changed.",e.what());}closeLog();return r;}
#ifndef _WIN32
int main(int c,char**v){return commandLine(c,v);}
#endif
