// Rebuilds the raid visuals patch (patch-O.mpq) for Turtle-based servers on top of the
// game tables that are installed right now. WoW 1.12.1 only.
#include "StormLib.h"
#include <algorithm>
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
  say("Raid visuals rebuild 1.0.1 for WoW 1.12.1 (mod version 1.4.18)\n");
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

  std::map<string,vector<char>> result;int warnings=0,restored=0;
  for(auto&t:TABLES){string f=dbcPath(t.name);const Mpq*base=nullptr,*server=nullptr;
    for(auto&m:under)if(m.has(f)){base=&m;if(!m.letter)server=&m;}
    if(!server)throw std::runtime_error(string("No server version of ")+t.name+" found");
    Dbc srv=Dbc::parse(server->read(f),server->name+": "+t.name);
    Dbc d=base==server?srv:Dbc::parse(base->read(f),base->name+": "+t.name);
    if(d.fields!=t.fields||srv.fields!=t.fields)throw std::runtime_error(string(t.name)+" has an unknown layout; stopping to be safe");
    Dbc prev;bool havePrev=old.has(f);if(havePrev)prev=Dbc::parse(old.read(f),"current patch-O: "+string(t.name));
    vector<u32> hd;if(base!=server)hd=fill(d,srv,t);
    say("%-22s from %-12s %6zu rows",t.name,base->name.c_str(),d.rows.size());
    if(!hd.empty())say("   + %zu rows that %s was missing, taken from %s",hd.size(),base->name.c_str(),server->name.c_str());
    if(havePrev){int n=0;for(auto&r:srv.rows)if(!prev.id.count(r[0])){n++;note("     restored %s %u  %s",t.name,r[0],t.label>=0?srv.text(r[t.label]).c_str():"");}
      if(n){restored+=n;say("   + %d server rows your current patch-O was hiding (listed in rebuild-log.txt)",n);}}
    std::set<u32> own;int applied=0;
    for(auto&e:edits){if(e.table!=low(t.name)+".dbc")continue;
      vector<u32> r;if(e.op=='I'){r.assign(t.fields,0);if(e.key>=0)r[0]=(u32)e.key;}
      else{auto i=d.id.find((u32)e.key);if(i==d.id.end()){say("   ! %s %lld no longer exists; that visual is skipped",t.name,e.key);warnings++;continue;}r=d.rows[i->second];}
      for(auto&c:e.num)r.at(c.first)=c.second;for(auto&c:e.txt)r.at(c.first)=d.add(c.second);
      if(e.op=='U')d.rows[d.id[(u32)e.key]]=r;
      else if(d.id.count(r[0])){if(!own.count(r[0])){say("   ! the server now uses %s %u itself; that visual is skipped",t.name,r[0]);warnings++;}continue;}
      else{own.insert(r[0]);d.push(r);}
      applied++;}
    if(t.keepExtras&&havePrev){auto x=fill(d,prev,t);if(!x.empty())say("   + %zu extra rows kept from your current patch-O (HD models/sounds)",x.size());}
    for(auto&r:srv.rows)if(!d.id.count(r[0]))throw std::runtime_error("internal check failed: a server row went missing");
    note("   %d visual edits applied",applied);result[f]=d.bytes();
    for(auto&m:over)if(m.has(f)){Dbc o=Dbc::parse(m.read(f),m.name);int n=0;for(auto&r:srv.rows)n+=!o.id.count(r[0]);say("   ! %s loads after patch-O and replaces this table%s",m.name.c_str(),n?(", hiding "+std::to_string(n)+" server rows").c_str():"");warnings++;}
  }
  // Other tables that HD mods replace can go stale in exactly the same way. Report only.
  say("\nChecking your other mods for the same problem...");vector<const Mpq*> all;for(auto&m:under)all.push_back(&m);for(auto&m:over)all.push_back(&m);bool stale=false;
  std::map<string,vector<const Mpq*>> where;for(auto*m:all){SFILE_FIND_DATA fd;HANDLE h=SFileFindFirstFile(m->h,"*.dbc",&fd,nullptr);if(h){do where[low(fd.cFileName)].push_back(m);while(SFileFindNextFile(h,&fd));SFileFindClose(h);}}
  for(auto&w:where){if(result.count(w.first))continue;bool ours=false;for(auto&r:result)ours|=low(r.first)==w.first;if(ours)continue;const Mpq*s=nullptr,*l=nullptr;for(auto*m:w.second)(m->letter?l:s)=m;if(!s||!l)continue;
    try{Dbc a=Dbc::parse(s->read(w.first),s->name),b=Dbc::parse(l->read(w.first),l->name);int n=0;for(auto&r:a.rows)if(!b.id.count(r[0])){n++;note("     %s hides %s %u",l->name.c_str(),w.first.c_str(),r[0]);}
      if(n){stale=true;say("   ! %s hides %d server rows in %s",l->name.c_str(),n,w.first.c_str());}}catch(std::exception&e){note("   (skipped %s: %s)",w.first.c_str(),e.what());}}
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
  say("\nDone. New %s is in place.",target.filename().string().c_str());say("%d hidden server rows restored, %d warning(s).",restored,warnings);return 0;}

int main(int c,char**v){int r=1;try{r=run(c,v);}catch(std::exception&e){say("\nSTOPPED: %s\nYour current patch-O.mpq was not changed.",e.what());}
  if(g_log)fclose(g_log);
#ifdef _WIN32
  if(!getenv("NO_PAUSE")){printf("\nPress Enter to close.");fflush(stdout);std::cin.clear();string s;std::getline(std::cin,s);}
#endif
  return r;}
