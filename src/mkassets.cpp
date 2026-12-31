// Packs a folder into an .mpq for this program: large blocks and LZMA. The game cannot read that, and never has to.
#include "StormLib.h"
#include <filesystem>
#include <cstdio>
#include <string>
#include <algorithm>
namespace fs=std::filesystem;int main(int c,char**v){HANDLE h;fs::remove(v[1]);SFILE_CREATE_MPQ i{};i.cbSize=sizeof i;i.dwMpqVersion=MPQ_FORMAT_VERSION_2;i.dwStreamFlags=STREAM_PROVIDER_FLAT|BASE_PROVIDER_FILE;i.dwFileFlags1=MPQ_FILE_DEFAULT_INTERNAL;i.dwSectorSize=0x200000;i.dwMaxFileCount=1024;if(!SFileCreateArchive2(v[1],&i,&h))return 1;int n=0;
 auto add=[&](fs::path p,std::string a){if(!SFileAddFileEx(h,p.string().c_str(),a.c_str(),MPQ_FILE_COMPRESS,MPQ_COMPRESSION_LZMA,MPQ_COMPRESSION_LZMA)){printf("fail %s\n",a.c_str());exit(1);}n++;};
 for(auto&e:fs::recursive_directory_iterator(v[2]))if(e.is_regular_file()){auto a=fs::relative(e.path(),v[2]).string();std::replace(a.begin(),a.end(),'/','\\');add(e.path(),a);}
 add(v[3],c>4?v[4]:"edits.txt");SFileCloseArchive(h);printf("%d files\n",n);}
