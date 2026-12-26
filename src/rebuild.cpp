// Rebuilds the raid visuals patch (patch-O.mpq) for servers with custom content on top of the
// game tables that are installed right now. WoW 1.12.1 only.
#include "StormLib.h"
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
namespace fs=std::filesystem;
using std::string; using std::vector; typedef uint32_t u32;

static FILE*g_log=nullptr;
static std::string g_root;   // game folder: shown on screen, kept out of the log so it can be shared
static void logLine(const char*t){if(!g_log)return;std::string s(t);if(!g_root.empty())for(size_t p;(p=s.find(g_root))!=std::string::npos;)s.replace(p,g_root.size(),"<game folder>");fputs(s.c_str(),g_log);fputc('\n',g_log);fflush(g_log);}
static void say(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);fputs(b,stdout);fputc('\n',stdout);fflush(stdout);logLine(b);}
static void note(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);logLine(b);}
static int g_warnings=0;
static void warn(const char*f,...){char b[4096];va_list a;va_start(a,f);vsnprintf(b,sizeof b,f,a);va_end(a);g_warnings++;say("   ! %s",b);}
// "3, 5, 10-14" keeps long lists of IDs readable
static string ranges(vector<u32> v){std::sort(v.begin(),v.end());string o;for(size_t i=0;i<v.size();){size_t j=i;while(j+1<v.size()&&v[j+1]<=v[j]+1)j++;if(!o.empty())o+=", ";o+=std::to_string(v[i]);if(v[j]!=v[i])o+="-"+std::to_string(v[j]);i=j+1;}return o;}
static void noteIds(const char*what,const vector<u32>&v){logLine((string("     ")+what+": "+ranges(v)).c_str());}
static string low(string s){for(auto&c:s)c=(char)tolower((unsigned char)c);return s;}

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
    DWORD hi=0,n=SFileGetFileSize(q,&hi),r=0;vector<char>d(n);bool ok=n==0||SFileReadFile(q,d.data(),n,&r,nullptr);SFileCloseFile(q);if(!ok||r!=n)throw std::runtime_error("cannot read "+f+" from "+name);return d;}};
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

static fs::path findData(fs::path p){for(;;){for(auto q:{p/"Data",p}){std::error_code e;if(fs::exists(q/"patch.MPQ",e)&&fs::exists(q/"dbc.MPQ",e))return q;}if(!p.has_parent_path()||p==p.parent_path())return{};p=p.parent_path();}}

static int run(int argc,char**argv){
  fs::path exe=fs::absolute(argv[0]).parent_path();
#ifdef _WIN32
  {char b[MAX_PATH];if(GetModuleFileNameA(nullptr,b,MAX_PATH))exe=fs::path(b).parent_path();}
#endif
  bool check=false;fs::path given;for(int i=1;i<argc;i++){if(string(argv[i])=="--check")check=true;else given=argv[i];}
  g_log=fopen((exe/"rebuild-log.txt").string().c_str(),"w");
  say("Raid visuals rebuild 1.1.1 for WoW 1.12.1 (raid visuals 1.4.18, plus 1 by this project)\n");
  fs::path data=findData(given.empty()?exe:fs::absolute(given));
  while(data.empty()){printf("Game folder not found next to this tool.\nPaste the path of your 1.12.1 game folder and press Enter: ");fflush(stdout);string s;if(!std::getline(std::cin,s)||s.empty())return 1;s.erase(std::remove(s.begin(),s.end(),'"'),s.end());data=findData(fs::path(s));}
  g_root=data.parent_path().string();
  say("Game data: %s\n",data.string().c_str());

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
  auto edits=parseEdits(assets.read("edits.txt"));

  std::map<string,vector<char>> result;size_t added=0;size_t repaired=0;Dbc models,srvModels,items;
  for(auto&t:TABLES){string f=dbcPath(t.name);const Mpq*base=nullptr,*server=nullptr;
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
      if(n){say("   + %d server rows your current patch-O was hiding",n);noteIds("restored",back);if(!list.empty())logLine(("     names: "+list+(names.size()>60?" and more":"")).c_str());}}
    std::set<u32> own;int applied=0;
    for(auto&e:edits){if(e.table!=low(t.name)+".dbc")continue;
      vector<u32> r;if(e.op=='I'){r.assign(t.fields,0);if(e.key>=0)r[0]=(u32)e.key;}
      else{auto i=d.id.find((u32)e.key);if(i==d.id.end()){warn("%s %lld no longer exists; that visual is skipped",t.name,e.key);continue;}r=d.rows[i->second];}
      for(auto&c:e.num)r.at(c.first)=c.second;for(auto&c:e.txt)r.at(c.first)=d.add(c.second);
      if(e.op=='U')d.rows[d.id[(u32)e.key]]=r;
      else if(d.id.count(r[0])){if(!own.count(r[0]))warn("the server now uses %s %u itself; that visual is skipped",t.name,r[0]);continue;}
      else{own.insert(r[0]);d.push(r);}
      applied++;}
    if(t.keepExtras&&havePrev){auto x=fill(d,prev,t);if(!x.empty())say("   + %zu extra rows kept from your current patch-O (HD models/sounds)",x.size());}
    for(auto&r:srv.rows)if(!d.id.count(r[0]))throw std::runtime_error("internal check failed: a server row went missing");
    note("   %d visual edits applied",applied);result[f]=d.bytes();if(string(t.name)=="CreatureModelData"){models=d;srvModels=srv;}
    for(auto&m:over)if(m.has(f)){Dbc o=Dbc::parse(m.read(f),m.name);int n=0;for(auto&r:srv.rows)n+=!o.id.count(r[0]);warn("%s loads after patch-O and replaces this table, so these %d visual edits do nothing%s",m.name.c_str(),applied,n?(". It also hides "+std::to_string(n)+" server rows").c_str():"");}
  }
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
  // Footprints: only for known models, and only when the entry points to a picture that does not exist.
  {const string f="DBFilesClient\\FootprintTextures.dbc";const Mpq*m=nullptr;for(auto&x:under)if(x.has(f))m=&x;for(auto&x:over)if(x.has(f))m=&x;int n=0;
    if(m&&models.fields==16){Dbc pics=Dbc::parse(m->read(f),m->name+": FootprintTextures");
      for(auto&p:PRINTS){auto i=models.id.find(p.model);if(i==models.id.end()||!pics.id.count(p.picture))continue;auto&r=models.rows[i->second];if(r[6]!=0||pics.id.count(0))continue;
        r[6]=p.picture;memcpy(&r[7],&p.length,4);memcpy(&r[8],&p.width,4);note("     footprints set for model %u  %s",p.model,models.text(r[2]).c_str());n++;}
      if(n){say("Footprints: %d creatures without a valid footprint now have one",n);result[dbcPath("CreatureModelData")]=models.bytes();}}}
  // Every other table that a mod replaces: report only.
  say("\nChecking your other mods...");vector<const Mpq*> all;for(auto&m:under)all.push_back(&m);for(auto&m:over)all.push_back(&m);bool stale=false;
  std::map<string,vector<const Mpq*>> where;for(auto*m:all){SFILE_FIND_DATA fd;HANDLE h=SFileFindFirstFile(m->h,"*.dbc",&fd,nullptr);if(h){do where[low(fd.cFileName)].push_back(m);while(SFileFindNextFile(h,&fd));SFileFindClose(h);}}
  std::set<string> done;for(auto&r:result)done.insert(low(r.first));for(auto&t:REPAIRS)done.insert(low(dbcPath(t.name)));
  std::map<string,int> looks;
  for(auto&w:where){if(done.count(w.first))continue;const Mpq*s=nullptr,*l=nullptr;for(auto*m:w.second)(m->letter?l:s)=m;if(!s||!l)continue;
    try{Dbc a=Dbc::parse(s->read(w.first),s->name),b=Dbc::parse(l->read(w.first),l->name);const Looks*k=nullptr;for(auto&x:LOOKS)if(w.first==x.file&&a.fields==x.fields&&b.fields==x.fields)k=&x;
      if(k){std::set<vector<u32>> have,gone;auto key=[&](const vector<u32>&r){vector<u32> o;for(int c:k->key)o.push_back(r[c]);return o;};for(auto&r:b.rows)have.insert(key(r));for(auto&r:a.rows)if(!have.count(key(r)))gone.insert(key(r));
        if(!gone.empty()){looks[l->name]+=(int)gone.size();note("     %s lacks %zu looks in %s",l->name.c_str(),gone.size(),w.first.c_str());}continue;}
      vector<u32> h;for(auto&r:a.rows)if(!b.id.count(r[0]))h.push_back(r[0]);
      if(!h.empty()&&w.first=="dbfilesclient\\helmetgeosetvisdata.dbc"&&items.fields==23){std::set<u32> used;for(auto&r:items.rows){used.insert(r[12]);used.insert(r[13]);}bool any=false;for(u32 x:h)any|=used.count(x)>0;
        if(!any){note("     %s lacks %zu rows in %s. No item uses them, so nothing is missing.",l->name.c_str(),h.size(),w.first.c_str());continue;}}
      if(!h.empty()){stale=true;warn("%s hides %zu server rows in %s",l->name.c_str(),h.size(),w.first.c_str());noteIds("hidden",h);}}catch(std::exception&e){note("   (skipped %s: %s)",w.first.c_str(),e.what());}}
  for(auto&x:looks){stale=true;warn("%s has its own list of character looks, without %d newer hair, skin and face entries.",x.first.c_str(),x.second);say("     Left alone on purpose: the character models of that mod may not have them.");}
  if(!stale)say("   none found");
  if(check){say("\nCheck only: nothing was changed.");return 0;}

  fs::path tmp=data/"patch-O.rebuild.tmp";std::error_code ec;assets.close();fs::copy_file(ap,tmp,fs::copy_options::overwrite_existing);fs::permissions(tmp,fs::perms::owner_write,fs::perm_options::add,ec);
  try{HANDLE h;if(!SFileOpenArchive(tmp.string().c_str(),0,0,&h))throw std::runtime_error("cannot write the new patch");
    bool ok=SFileRemoveFile(h,"edits.txt",0);
    for(auto&r:result){HANDLE q;ok=ok&&SFileCreateFile(h,r.first.c_str(),0,(DWORD)r.second.size(),0,MPQ_FILE_COMPRESS|MPQ_FILE_REPLACEEXISTING,&q);if(!ok)break;ok=SFileWriteFile(q,r.second.data(),(DWORD)r.second.size(),MPQ_COMPRESSION_ZLIB);ok=SFileFinishFile(q)&&ok;}
    ok=SFileCloseArchive(h)&&ok;if(!ok)throw std::runtime_error("writing the new patch failed (is the disk full?)");
    Mpq v;if(!v.open(tmp))throw std::runtime_error("the new patch cannot be read back");bool same=true;try{for(auto&r:result)same=same&&v.read(r.first)==r.second;}catch(...){same=false;}v.close();if(!same)throw std::runtime_error("the new patch failed its check");
    old.close();
    if(haveO){fs::path bd=data.parent_path()/"Raid visuals backup";fs::create_directories(bd);char ts[32];time_t n=time(nullptr);strftime(ts,sizeof ts,"%Y-%m-%d %H%M%S",localtime(&n));fs::path b=bd/(string("patch-O ")+ts+".mpq");
      fs::rename(target,b,ec);if(ec)throw std::runtime_error("cannot replace patch-O.mpq. Close the game and try again.");say("\nOld patch saved as: %s",b.string().c_str());
      fs::rename(tmp,target,ec);if(ec){std::error_code e2;fs::rename(b,target,e2);throw std::runtime_error("cannot put the new patch in place; your old one was put back");}}
    else fs::rename(tmp,target);
  }catch(...){fs::remove(tmp,ec);throw;}
  say("\nDone. New %s is in place.",target.filename().string().c_str());say("Added %zu server rows that your mods lack, repaired %zu broken creatures, %d warning(s).",added,repaired,g_warnings);return 0;}

int main(int c,char**v){int r=1;try{r=run(c,v);}catch(std::exception&e){say("\nSTOPPED: %s\nYour current patch-O.mpq was not changed.",e.what());}
  if(g_log)fclose(g_log);
#ifdef _WIN32
  if(!getenv("NO_PAUSE")){printf("\nPress Enter to close.");fflush(stdout);std::cin.clear();string s;std::getline(std::cin,s);}
#endif
  return r;}
