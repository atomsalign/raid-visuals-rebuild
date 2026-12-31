// Looks for new visuals on the GitHub page of this project and gets them. Nothing else is ever downloaded, and never a program.
#pragma once
#include <filesystem>
#include <functional>
#include <string>
#include <vector>
struct Online{std::string version,file,url,sha256;};
// The newest release. `file` is empty when it needs a newer program. Throws std::runtime_error when GitHub does not answer.
Online newestRelease();
std::vector<Online> onlineTests();                    // the test files, also of releases that are not final
// Writes to `to` only when all of it has arrived and has the SHA-256 that GitHub gives.
void getFile(const Online&,const std::filesystem::path&to,const std::function<void(int)>&percent);
bool newer(const std::string&a,const std::string&b);  // is version a newer than b
std::string sha256(const std::filesystem::path&);
