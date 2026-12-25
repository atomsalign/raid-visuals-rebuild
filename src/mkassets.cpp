#include "StormLib.h"
#include <filesystem>
#include <cstdio>
#include <string>
#include <algorithm>
namespace fs=std::filesystem;int main(int c,char**v){HANDLE h;fs::remove(v[1]);if(!SFileCreateArchive(v[1],MPQ_CREATE_LISTFILE|MPQ_CREATE_ARCHIVE_V1,1024,&h))return 1;int n=0;
 auto add=[&](fs::path p,std::string a){if(!SFileAddFileEx(h,p.string().c_str(),a.c_str(),MPQ_FILE_COMPRESS,MPQ_COMPRESSION_ZLIB,MPQ_COMPRESSION_ZLIB)){printf("fail %s\n",a.c_str());exit(1);}n++;};
 for(auto&e:fs::recursive_directory_iterator(v[2]))if(e.is_regular_file()){auto a=fs::relative(e.path(),v[2]).string();std::replace(a.begin(),a.end(),'/','\\');add(e.path(),a);}
 add(v[3],"edits.txt");SFileCloseArchive(h);printf("%d files\n",n);}
