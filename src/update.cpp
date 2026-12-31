#include <windows.h>
#include <winhttp.h>
#include <bcrypt.h>
#include <fstream>
#include <memory>
#include <stdexcept>
#include "update.h"
using std::string;using std::vector;namespace fs=std::filesystem;

// The kind of raid-visuals-assets.mpq this program understands. It goes up when a new one needs a new program.
static const string FILE_NAME="raid-visuals-assets-1.mpq";
#ifndef UPDATE_SERVER
#define UPDATE_SERVER L"api.github.com"
#define UPDATE_PORT INTERNET_DEFAULT_HTTPS_PORT
#define UPDATE_FLAGS WINHTTP_FLAG_SECURE
#define UPDATE_FILES "https://github.com/atomsalign/raid-visuals-rebuild/releases/download/"
#endif

struct Close{void operator()(void*h)const{if(h)WinHttpCloseHandle(h);}};typedef std::unique_ptr<void,Close> Net;
static void read(const wchar_t*server,int port,DWORD flags,const std::wstring&path,size_t most,const std::function<void(const char*,size_t,size_t)>&use){
  auto fail=[]{throw std::runtime_error("no connection with GitHub");};Net s(WinHttpOpen(L"raid-visuals-rebuild",WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY,WINHTTP_NO_PROXY_NAME,WINHTTP_NO_PROXY_BYPASS,0));if(!s)s.reset(WinHttpOpen(L"raid-visuals-rebuild",WINHTTP_ACCESS_TYPE_DEFAULT_PROXY,WINHTTP_NO_PROXY_NAME,WINHTTP_NO_PROXY_BYPASS,0));if(!s)fail();
  WinHttpSetTimeouts(s.get(),6000,6000,10000,20000);Net c(WinHttpConnect(s.get(),server,(INTERNET_PORT)port,0));if(!c)fail();Net r(WinHttpOpenRequest(c.get(),L"GET",path.c_str(),nullptr,WINHTTP_NO_REFERER,WINHTTP_DEFAULT_ACCEPT_TYPES,flags));if(!r)fail();
  if(!WinHttpSendRequest(r.get(),L"Accept: application/vnd.github+json, application/octet-stream\r\n",(DWORD)-1,nullptr,0,0,0)||!WinHttpReceiveResponse(r.get(),nullptr))fail();
  DWORD code=0,n=sizeof code,size=0;WinHttpQueryHeaders(r.get(),WINHTTP_QUERY_STATUS_CODE|WINHTTP_QUERY_FLAG_NUMBER,nullptr,&code,&n,nullptr);if(code!=200)throw std::runtime_error(code==403||code==429?"GitHub is busy, try again later":"GitHub answers with "+std::to_string(code));n=sizeof size;WinHttpQueryHeaders(r.get(),WINHTTP_QUERY_CONTENT_LENGTH|WINHTTP_QUERY_FLAG_NUMBER,nullptr,&size,&n,nullptr);
  vector<char> b(65536);size_t all=0;for(;;){DWORD got=0;if(!WinHttpReadData(r.get(),b.data(),(DWORD)b.size(),&got))fail();if(!got)break;all+=got;if(all>most)throw std::runtime_error("the file is too large");use(b.data(),got,size);}if(size&&all<size)fail();}
static string text(const std::wstring&path){string o;read(UPDATE_SERVER,UPDATE_PORT,UPDATE_FLAGS,path,8u<<20,[&](const char*p,size_t n,size_t){o.append(p,n);});return o;}

static string value(const string&j,const string&key,size_t from,size_t to){string k="\""+key+"\":";size_t a=j.find(k,from);if(a==string::npos||a>=to)return"";a+=k.size();while(a<to&&j[a]==' ')a++;if(a>=to||j[a]!='"')return"";size_t b=j.find('"',a+1);return b==string::npos?"":j.substr(a+1,b-a-1);}
// The files in an answer of GitHub. Text that people write there has \" for a quote, so it never looks like one of these.
static vector<Online> files(const string&j){vector<Online> v;size_t was=0;for(;;){size_t a=j.find("\"browser_download_url\":",was);if(a==string::npos)break;Online o;o.url=value(j,"browser_download_url",a,j.size());string d;for(size_t p=was;(p=j.find("\"digest\":",p))!=string::npos&&p<a;p++)d=value(j,"digest",p,a);
    if(d.rfind("sha256:",0)==0)o.sha256=d.substr(7);o.file=o.url.substr(o.url.rfind('/')+1);was=a+10;if(o.url.rfind(UPDATE_FILES,0)==0&&o.sha256.size()==64&&o.file.find_first_not_of("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")==string::npos)v.push_back(o);}return v;}

Online newestRelease(){string j=text(L"/repos/atomsalign/raid-visuals-rebuild/releases/latest");Online o;string t=value(j,"tag_name",0,j.size());if(t.size()<2||t[0]!='v')throw std::runtime_error("GitHub gives an unknown answer");for(auto&f:files(j))if(f.file==FILE_NAME)o=f;o.version=t.substr(1);return o;}
vector<Online> onlineTests(){vector<Online> v;for(auto&f:files(text(L"/repos/atomsalign/raid-visuals-rebuild/releases?per_page=20"))){bool had=false;for(auto&x:v)had|=x.file==f.file;if(!had&&v.size()<12&&f.file.rfind("test-",0)==0&&f.file.size()>9&&f.file.substr(f.file.size()-4)==".mpq")v.push_back(f);}return v;}

struct Hash{BCRYPT_ALG_HANDLE a=nullptr;BCRYPT_HASH_HANDLE h=nullptr;Hash(){if(BCryptOpenAlgorithmProvider(&a,BCRYPT_SHA256_ALGORITHM,nullptr,0)||BCryptCreateHash(a,&h,nullptr,0,nullptr,0,0))throw std::runtime_error("cannot check files on this Windows");}
  void add(const char*p,size_t n){BCryptHashData(h,(PUCHAR)p,(ULONG)n,0);}string end(){unsigned char d[32];BCryptFinishHash(h,d,32,0);string s;char b[3];for(auto c:d){snprintf(b,3,"%02x",c);s+=b;}return s;}~Hash(){if(h)BCryptDestroyHash(h);if(a)BCryptCloseAlgorithmProvider(a,0);}};
string sha256(const fs::path&p){std::ifstream f(p,std::ios::binary);if(!f)return"";Hash h;vector<char> b(1<<20);while(f.read(b.data(),b.size())||f.gcount())h.add(b.data(),(size_t)f.gcount());return h.end();}

void getFile(const Online&o,const fs::path&to,const std::function<void(int)>&percent){
  fs::path part=to;part+=".part";std::error_code ec;try{{std::ofstream f(part,std::ios::binary);if(!f)throw std::runtime_error("cannot write in the folder of this program");Hash h;size_t have=0;std::wstring u(o.url.begin(),o.url.end());URL_COMPONENTS c{};c.dwStructSize=sizeof c;wchar_t host[256],path[2048];c.lpszHostName=host;c.dwHostNameLength=256;c.lpszUrlPath=path;c.dwUrlPathLength=2048;if(!WinHttpCrackUrl(u.c_str(),0,0,&c))throw std::runtime_error("GitHub gives an unknown answer");
      read(host,c.nPort,UPDATE_FLAGS,path,200u<<20,[&](const char*p,size_t n,size_t all){f.write(p,n);h.add(p,n);have+=n;if(all)percent((int)(have*100/all));});f.close();if(!f)throw std::runtime_error("cannot write the file. Is the disk full?");if(h.end()!=o.sha256)throw std::runtime_error("the file did not arrive in one piece");}
    fs::rename(part,to,ec);if(ec)throw std::runtime_error("cannot replace "+to.filename().string());}catch(...){fs::remove(part,ec);throw;}}
bool newer(const string&a,const string&b){auto n=[](const string&s){vector<int> v;size_t i=0;while(i<s.size()&&v.size()<4){v.push_back(atoi(s.c_str()+i));i=s.find('.',i);if(i==string::npos)break;i++;}v.resize(4);return v;};return n(a)>n(b);}
