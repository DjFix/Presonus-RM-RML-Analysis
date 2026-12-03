#include "presonus/surface/SubAssignPageComponent.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <string>
#include <unordered_map>
#include <vector>
using namespace Core::Portable;
static bool capture = false;
static std::unordered_map<Parameter *, std::string> identities;
static std::vector<std::string> events;
std::string value(Parameter *p) {
  if (!p)
    return "null";
  auto it = identities.find(p);
  if (it == identities.end())
    std::abort();
  return it->second;
}
struct Observer final : Component {
  int slot = 0;
  void paramChanged(Parameter *p, int message) override {
    if (capture && message == Parameter::kChanged) {
      auto *alias = AliasParam::cast(p);
      if (!alias)
        std::abort();
      events.push_back("[" + std::to_string(slot) + ",\"" +
                       value(alias->getOriginal()) + "\"]");
    }
  }
};
struct PageBindings final : presonus::page::Bindings {
  const Presonus::PageComponent *current = nullptr;
  void *castOwner(void *owner, int classId) const override {
    if (owner != this || classId != 1296843588)
      std::abort();
    return owner;
  }
  const void *currentPage(void *) const override { return current; }
  void stopTextInput(void *, bool) const override { std::abort(); }
  bool isEditingText(void *) const override { std::abort(); }
};
ParamInfo info(int tag, const char *name = "", bool alias = false) {
  ParamInfo p{};
  p.type = alias ? ParamInfo::kAlias : ParamInfo::kFloat;
  p.tag = tag;
  p.minValue = 0;
  p.maxValue = 1;
  std::snprintf(p.name, sizeof p.name, "%s", name);
  return p;
}
int main(int argc, char **argv) {
  if (argc != 10)
    return 2;
  const int visible = std::atoi(argv[1]), mixer = std::atoi(argv[2]),
            hasSubs = std::atoi(argv[3]), subcount = std::atoi(argv[4]),
            selected = std::atoi(argv[5]), count = std::atoi(argv[6]),
            offset = std::atoi(argv[7]), slots = std::atoi(argv[8]),
            sourcepattern = std::atoi(argv[9]);
  PageBindings pageBindings;
  Presonus::PageComponent page(&pageBindings, pageBindings);
  pageBindings.current = visible ? &page : nullptr;
  Presonus::MixerClientComponentBase identity;
  presonus::surface::MixerPageView view;
  presonus::surface::BorrowedMixerPageAccess access;
  Component inputs, returns, subs, old, absent;
  auto oldInfo = info(9000);
  old.addParameters(&oldInfo, 1, true);
  identities[old.getParameterAt(0)] = "old";
  for (int i = 0; i < count; ++i) {
    auto *item = new Component;
    inputs.addChild(item);
    if (!sourcepattern || i % 3 != 0) {
      auto p = info(1);
      item->addParameters(&p, 1, true);
      identities[item->getParameterByTag(1)] = std::to_string(i) + ":1";
    }
    if (!sourcepattern || (i + 1) % 3 != 0) {
      auto p = info(256 + selected);
      item->addParameters(&p, 1, true);
      identities[item->getParameterByTag(p.tag)] =
          std::to_string(i) + ":" + std::to_string(p.tag);
    }
  }
  for (int i = 0; i < subcount; ++i)
    subs.addChild(new Component);
  view.identity = &identity;
  view.channels[0] = &inputs;
  view.channels[2] = &returns;
  view.channels[4] = hasSubs ? &subs : nullptr;
  view.slave = nullptr;
  view.selected =
      selected >= 0 && selected < subcount ? subs.getChild(selected) : &absent;
  access.registerView(view);
  std::array<Observer, 32> observers;
  Presonus::Surface::SubAssignPageComponent target(&access, &page);
  target.setMixerComponent(mixer ? &identity : nullptr);
  target.listOffset = offset;
  std::array<int, 32> kinds{};
  for (int slot = 0; slot < 32; ++slot) {
    const int kind = slots == 0 ? 2 : slots == 1 ? slot % 3 : slot % 2 ? 1 : 2;
    kinds[slot] = kind;
    if (!kind)
      continue;
    char name[32];
    std::snprintf(name, sizeof name,
                  slot % 2 ? "assign_slot_%02d" : "assign_slot_name_%02d",
                  slot / 2 + 1);
    auto p = info(1000 + slot, name, kind == 2);
    target.addParameters(&p, 1, true);
    if (kind == 2) {
      auto *alias = AliasParam::cast(target.getParameterByTag(p.tag));
      if (!alias)
        return 3;
      alias->setOriginal(old.getParameterAt(0));
      observers[slot].slot = slot;
      alias->addObserver(&observers[slot]);
    }
  }
  capture = true;
  target.updateParams();
  capture = false;
  std::cout << "{\"items\":" << target.items.count() << ",\"slots\":[";
  for (int slot = 0; slot < 32; ++slot) {
    if (slot)
      std::cout << ',';
    std::string v = "missing";
    if (kinds[slot] == 1)
      v = "numeric";
    if (kinds[slot] == 2) {
      auto *alias = AliasParam::cast(target.getParameterByTag(1000 + slot));
      v = value(alias->getOriginal());
      alias->removeObserver(&observers[slot]);
    }
    std::cout << '"' << v << '"';
  }
  std::cout << "],\"events\":[";
  for (unsigned i = 0; i < events.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << events[i];
  }
  std::cout << "]}\n";
}
