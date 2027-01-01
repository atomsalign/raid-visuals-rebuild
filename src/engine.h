// What the window and the patcher share.
#pragma once
#include <filesystem>
#include <functional>
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>
constexpr const char*VERSION="1.4.2";

// Every danger zone of this project, from visuals.txt in raid-visuals-assets.mpq. Each one belongs to its own spells, so you
// can turn it off by itself, also when another boss uses the same picture.
struct Warning{std::string id,model;std::vector<unsigned> spells;bool moves=false,dot=false,cross=false,lies=false,done=false;float round=20,pose=1;};
struct Both{std::string en,zh;};
struct Row{std::string id;Both boss,spell,text;};
struct Raid{Both name;std::vector<Row> rows;Both about;};
// Zones at the feet of a boss, the model of that boss, and the hidden scale the zone was drawn for. Some models enlarge
// everything at their feet (attachment 19), and HD models do that by another amount than the original.
struct Feet{std::string file,boss;float drawn;};
// `plain` is the look of each spell in the game itself. The spell list of a server sometimes points at the danger zones
// already, so turning one off means putting this back.
struct Visuals{std::string text;std::vector<Warning> zones;std::vector<Feet> feet;std::vector<Raid> raids;std::map<unsigned,unsigned> plain;};
const Visuals&visuals();
bool readVisuals(const std::vector<char>&);        // false, and nothing changes, when the file is not right
const Warning*findWarning(const std::string&id);

// Test mode: a few spells of each class that you can use anywhere. `kit` and `visual` are what the game copies, `part` says
// when the zone shows: 4 as long as the spell is on you, 1 while you cast. The first druid spells were tested in the game.
struct Caster{const char*id,*name,*chinese;std::vector<unsigned> spells;unsigned kit,visual;int part;};
struct Class{const char*id,*name,*chinese;std::vector<Caster> casters;};
const std::vector<Class>&classes();
// A zone on one of those spells: one of the warnings above, or a new design from a test file. A test file is an .mpq in the
// folder "tests" with the pictures, the models and test.txt. Every line of test.txt is: name | model
struct Test{std::string caster,zone;std::filesystem::path pack;std::string model,title;};      // `title` is for a design from a test file
struct Design{std::string name,model;};
struct Pack{std::filesystem::path file;std::string title;std::vector<Design> designs;};
std::vector<Pack> testPacks(const std::filesystem::path&home);

struct Options{
  std::filesystem::path game,home;                 // the Data folder is looked up from `game`; `home` is the folder of this program
  bool check=false,chickens=false,visuals=true,undo=false,moving=true,sameSize=false;
  std::set<std::string> off;                       // warnings that are turned off
  std::vector<Test> test;                          // test mode: what your own spells show
};
struct Outcome{size_t added=0,hidden=0,repaired=0;int warnings=0,chickens=0;bool saved=false;std::string undone;};
constexpr int STEPS=13;
extern std::function<void(int)> onStep;            // called with 1 to 13 while patching
extern Outcome outcome;
int rebuild(const Options&);                       // throws std::runtime_error with a text for the player
int commandLine(int,char**);
std::filesystem::path findData(std::filesystem::path);
void openLog(const std::filesystem::path&);
void closeLog();
bool usesLargePictures(const std::filesystem::path&game);
