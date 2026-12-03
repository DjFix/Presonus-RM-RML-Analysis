#include "presonus/surface/PresetsPageComponent.hpp"
#include "presonus/surface/ScenesPageComponent.hpp"
#include <array>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <new>
#include <string>
#include <vector>
using namespace Core::Portable;
using namespace Presonus::Surface;
using namespace presonus::surface;
struct Allocation {
  void *p;
  std::size_t n;
  bool live;
};
static Allocation arrays[4096];
static unsigned arrayCount, extraCount, aliasCount, expectedChildren, children,
    aliasFrees, sceneFrees, presetFrees;
static void *extraStorage, *aliasStorage, *sceneStorage, *presetStorage;
static std::array<void *, 16> ownedAliases{};
static bool capture, extraReleased, aliasReleased;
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
  if (capture && p == extraStorage && p) {
    extraReleased = true;
    events.push_back("extra_storage_release");
  }
  if (capture && p == aliasStorage && p) {
    aliasReleased = true;
    events.push_back("alias_storage_release");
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
      if (p == ownedAliases[i])
        ++aliasFrees;
    if (p == sceneStorage)
      ++sceneFrees;
    if (p == presetStorage) {
      if (children != expectedChildren || aliasFrees != aliasCount)
        std::abort();
      ++presetFrees;
      events.push_back("preset_composition_storage_release");
    }
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Component {
  ~Child() override {
    if (capture)
      ++::children;
  }
};
struct Services final : PresetsPageDependencies {
  bool handlerAvailable() override { std::abort(); }
  int count(int) override { std::abort(); }
  const PresetEntry *preset(int, int) override { std::abort(); }
  void reload(int) override { std::abort(); }
  void defaultName(int, Core::CString128 &) override { std::abort(); }
  void categoryName(int, Core::CString128 &) override { std::abort(); }
  const char *emptyMarker() override { std::abort(); }
  void baseShow(bool) override { std::abort(); }
  bool visible() override { std::abort(); }
  void connect(const char *, Parameter *) override { std::abort(); }
  void recallOptions(Core::CString256 &) override { std::abort(); }
  void recall(const PresetEntry *, int, const Core::CString256 &) override {
    std::abort();
  }
  void remove(const PresetEntry *, int) override { std::abort(); }
  void store() override { std::abort(); }
  void startTextInput(Parameter *, const char *) override { std::abort(); }
};
extern "C" void
realComponentD2(Component *) asm("__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void
wrapComponentD2(Component *) asm("__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapComponentD2(Component *p) {
  if (capture && p == presetStorage) {
    if (extraReleased != (extraCount != 0) ||
        aliasReleased != (aliasCount != 0) || children || aliasFrees)
      std::abort();
    events.push_back("Component_provider_entry");
    realComponentD2(p);
    events.push_back("Component_provider_return");
    if (children != expectedChildren || aliasFrees != aliasCount)
      std::abort();
  } else
    realComponentD2(p);
}
extern "C" void
scenesD1(void *) asm("_ZN8Presonus7Surface19ScenesPageComponentD1Ev");
int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  extraCount = std::atoi(argv[1]);
  aliasCount = std::atoi(argv[2]);
  expectedChildren = std::atoi(argv[3]);
  if (extraCount > 3 || aliasCount > 16)
    return 3;
  ParamInfo numeric{};
  numeric.type = ParamInfo::kFloat;
  numeric.minValue = 0;
  numeric.maxValue = 1;
  NumericParam borrowedA(numeric), borrowedB(numeric);
  borrowedA.setValue(.25f, false);
  borrowedB.setValue(.75f, false);
  Core::Vector<Parameter *> external;
  for (unsigned i = 0; i < extraCount; ++i)
    external.add(i == 1 ? nullptr : i == 0 ? &borrowedA : &borrowedB);
  Component parameters;
  PresetsPageState state{0, 1, 0, -1, false, parameters};
  Services services;
  auto presets = std::make_unique<PresetsPageComponent>(state, services);
  presetStorage = presets.get();
  for (unsigned i = 0; i < aliasCount; ++i) {
    ParamInfo info{};
    info.type = ParamInfo::kAlias;
    info.tag = 2000 + i;
    presets->addParameters(&info, 1, true);
    auto *alias = AliasParam::cast(presets->getParameterByTag(info.tag));
    if (!alias)
      return 4;
    alias->setOriginal(&borrowedA);
    ownedAliases[i] = alias;
    presets->portableAliases().add(alias);
  }
  aliasStorage = presets->portableAliases().getItems();
  for (unsigned i = 0; i < expectedChildren; ++i)
    presets->addChild(new Child);
  unsigned before = arrayCount;
  auto *scene =
      new ScenesPageComponent(ScenesPageComponent::OwnPresetsPage{}, external,
                              &parameters, std::move(presets));
  sceneStorage = scene;
  unsigned allocations = 0;
  for (unsigned i = before; i < arrayCount; ++i)
    if (arrays[i].live) {
      extraStorage = arrays[i].p;
      ++allocations;
    }
  if (allocations != (extraCount ? 1u : 0u))
    return 5;
  capture = true;
  scenesD1(scene);
  capture = false;
  if (sceneFrees || presetFrees != 1 || children != expectedChildren ||
      aliasFrees != aliasCount || external.count() != int(extraCount))
    return 6;
  for (unsigned i = 0; i < extraCount; ++i)
    if (external.at(i) != (i == 1 ? nullptr : i == 0 ? &borrowedA : &borrowedB))
      return 7;
  borrowedA.setValue(.5f, true);
  borrowedB.setValue(.125f, true);
  if (borrowedA.getValue() != .5f || borrowedB.getValue() != .125f)
    return 8;
  ::operator delete(scene);
  std::cout << "{\"extra_count\":" << extraCount
            << ",\"alias_count\":" << aliasCount << ",\"children\":" << children
            << ",\"alias_objects_freed\":" << aliasFrees
            << ",\"scene_self_frees\":" << sceneFrees
            << ",\"preset_composition_frees\":" << presetFrees
            << ",\"borrowed_survive\":true,\"events\":[";
  for (unsigned i = 0; i < events.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << '"' << events[i] << '"';
  }
  std::cout << "]}\n";
}
