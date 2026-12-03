#include "presonus/surface/PageHeaderComponent.hpp"
#include <array>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <string>
#include <vector>
using namespace Core::Portable;
struct Allocation {
  void *p;
  std::size_t size;
  bool live;
};
static Allocation arrays[4096];
static unsigned arrayCount, aliasCount, childCount, expectedChildren,
    aliasFreed, subjectFreed, candidateFreed;
static bool capture, inComponent;
static void *watched;
static std::array<void *, 16> aliases{}, candidates{};
static unsigned candidateCount;
static std::vector<std::string> events;
void *operator new[](std::size_t n) {
  void *p = std::malloc(n ? n : 1);
  if (!p)
    throw std::bad_alloc();
  if (arrayCount == 4096)
    std::abort();
  arrays[arrayCount++] = {p, n, true};
  return p;
}
void operator delete[](void *p) noexcept {
  if (capture)
    for (unsigned i = 0; i < candidateCount; ++i)
      if (p == candidates[i]) {
        ++candidateFreed;
        events.push_back(inComponent ? "parameter_storage_release"
                                     : "alias_storage_release");
      }
  for (unsigned i = 0; i < arrayCount; ++i)
    if (arrays[i].p == p && arrays[i].live) {
      arrays[i].live = false;
      break;
    }
  std::free(p);
}
void operator delete[](void *p, std::size_t) noexcept {
  ::operator delete[](p);
}
void operator delete(void *p) noexcept {
  if (capture) {
    for (unsigned i = 0; i < aliasCount; ++i)
      if (p == aliases[i])
        ++aliasFreed;
    if (p == watched) {
      if (aliasFreed != aliasCount || childCount != expectedChildren ||
          candidateFreed != (aliasCount ? 2u : 0u))
        std::abort();
      ++subjectFreed;
      events.push_back("subject_delete");
    }
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Component {
  ~Child() override {
    if (capture)
      ++childCount;
  }
};
extern "C" void
realComponentD2(Component *) asm("__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void
wrapComponentD2(Component *p) asm("__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapComponentD2(Component *p) {
  if (capture && p == watched) {
    if (candidateFreed != (aliasCount ? 1u : 0u) || aliasFreed || childCount)
      std::abort();
    events.push_back("Component_provider_entry");
    inComponent = true;
    realComponentD2(p);
    inComponent = false;
    events.push_back("Component_provider_return");
  } else
    realComponentD2(p);
}
extern "C" void
headerD1(void *) asm("_ZN8Presonus7Surface19PageHeaderComponentD1Ev");
extern "C" void
headerD0(void *) asm("_ZN8Presonus7Surface19PageHeaderComponentD0Ev");
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  const bool deleting = std::string(argv[1]) == "D0";
  aliasCount = std::atoi(argv[2]);
  expectedChildren = std::atoi(argv[3]);
  if (aliasCount > 16)
    return 3;
  ParamInfo labelInfo{};
  labelInfo.type = ParamInfo::kString;
  labelInfo.tag = 100;
  StringParam label(labelInfo);
  label.fromString("borrowed-label", false);
  ParamInfo originalInfo{};
  originalInfo.type = ParamInfo::kFloat;
  originalInfo.minValue = 0;
  originalInfo.maxValue = 1;
  NumericParam original(originalInfo);
  auto *subject = new Presonus::Surface::PageHeaderComponent("header", &label);
  for (unsigned i = 0; i < aliasCount; ++i) {
    std::string name = "a" + std::to_string(i);
    subject->addAlias(i, name.c_str());
    auto *p = subject->getParameterByTag(i);
    if (!p || !AliasParam::cast(p))
      return 4;
    aliases[i] = p;
    if (!subject->connectParameter(name.c_str(), &original))
      return 5;
  }
  for (unsigned i = 0; i < expectedChildren; ++i)
    subject->addChild(new Child);
  for (unsigned i = 0; i < arrayCount; ++i)
    if (arrays[i].live && aliasCount &&
        arrays[i].size >= aliasCount * sizeof(void *)) {
      bool match = true;
      for (unsigned j = 0; j < aliasCount; ++j) {
        void *p;
        std::memcpy(
            &p, static_cast<unsigned char *>(arrays[i].p) + j * sizeof(void *),
            sizeof p);
        if (p != aliases[j]) {
          match = false;
          break;
        }
      }
      if (match)
        candidates[candidateCount++] = arrays[i].p;
    }
  if (candidateCount != (aliasCount ? 2u : 0u))
    return 6;
  watched = subject;
  capture = true;
  if (deleting)
    headerD0(subject);
  else
    headerD1(subject);
  capture = false;
  if (subjectFreed != unsigned(deleting) || aliasFreed != aliasCount ||
      childCount != expectedChildren ||
      candidateFreed != (aliasCount ? 2u : 0u))
    return 7;
  char text[64]{};
  label.toString(text, sizeof text);
  if (std::strcmp(text, "borrowed-label"))
    return 8;
  original.setValue(.75f, true);
  if (original.getValue() != .75f)
    return 9;
  if (!deleting)
    ::operator delete(subject);
  std::cout << "{\"alias_count\":" << aliasCount
            << ",\"children\":" << childCount
            << ",\"alias_objects_freed\":" << aliasFreed
            << ",\"subject_frees\":" << subjectFreed
            << ",\"borrowed_survive\":true,\"events\":[";
  for (unsigned i = 0; i < events.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << '"' << events[i] << '"';
  }
  std::cout << "]}\n";
}
