#include "presonus/surface/GroupsPageComponent.hpp"
#include <array>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <string>
#include <vector>
using namespace Core::Portable;
static bool capture = false;
static std::vector<std::string> events;
struct Observer : ParamObserverBase {
  std::string role;
  void paramChanged(Parameter *, int msg) override {
    if (capture && msg == 2)
      events.push_back("[\"edit\",\"" + role + "\"]");
  }
};
struct Number : NumericParam {
  std::string role;
  Number(const ParamInfo &i, std::string r)
      : NumericParam(i), role(std::move(r)) {}
  void setValue(float f, bool edit) override {
    if (capture) {
      unsigned bits;
      std::memcpy(&bits, &f, 4);
      events.push_back("[\"set\",\"" + role + "\"," + std::to_string(bits) +
                       "," + std::to_string(edit) + "]");
    }
    NumericParam::setValue(f, edit);
  }
};
struct Deps : presonus::surface::GroupsPageDependencies {
  void refreshList() override { std::abort(); }
  void doselect() override { std::abort(); }
  void observeGroup(Component *) override { std::abort(); }
};
struct Access : presonus::surface::BorrowedMixerPageAccess {
  Presonus::MixerClientComponentBase main, secondary;
  presonus::surface::MixerPageView mv, sv;
  presonus::surface::MixerSelectionView ms, ss;
  Component mainRoot, slaveRoot;
  Access() {
    mv.identity = &main;
    sv.identity = &secondary;
    mv.selectionState = &ms;
    sv.selectionState = &ss;
    mv.root = &mainRoot;
    sv.root = &slaveRoot;
    mv.slave = &secondary;
    sv.slave = nullptr;
    mv.groupTree = &mainRoot;
    sv.groupTree = &slaveRoot;
    mv.selected = nullptr;
    sv.selected = nullptr;
    for (auto *v : {&mv, &sv}) {
      for (auto &x : v->channels)
        x = nullptr;
      registerView(*v);
    }
  }
};
struct Mapping : Presonus::IMappingController {
  Parameter *values[7]{};
  int getModifiers() const override { std::abort(); }
  int getRadioValue(int, int) const override { std::abort(); }
  int getBankScrollingOffset() const override { std::abort(); }
  Parameter *getParamByTag(int tag) const override {
    return tag >= 0 && tag < 7 ? values[tag] : nullptr;
  }
  Parameter *getMainScreenParamByTag(int) const override { std::abort(); }
  bool isDisplayEncoderLocked() const override { std::abort(); }
  bool areFadersLockedToMainMix() const override { std::abort(); }
  void encoderChanged(int) const override { std::abort(); }
  void onSelectedChannelChanged() override { std::abort(); }
  void selectedChannelUpdated() override { std::abort(); }
  void setRadioGroup(int, int, int, bool) override { std::abort(); }
  void onDeviceDisconnected() override { std::abort(); }
};
struct Groups : Presonus::Surface::GroupsPageComponent {
  using GroupsPageComponent::GroupsPageComponent;
  void add(Parameter *p) { paramList.add(p); }
};
static ParamInfo info(int tag) {
  ParamInfo i{};
  i.type = ParamInfo::kFloat;
  i.tag = tag;
  i.minValue = -100;
  i.maxValue = 100;
  return i;
}
template <class T> void array(const T &v) {
  std::cout << '[';
  bool first = true;
  for (auto x : v) {
    if (!first)
      std::cout << ',';
    first = false;
    std::cout << x;
  }
  std::cout << ']';
}
int main(int argc, char **argv) {
  if (argc != 11)
    return 2;
  std::string kind = argv[1];
  int hasGroup = std::atoi(argv[2]), selected = std::atoi(argv[3]),
      hasMixer = std::atoi(argv[4]), hasSlave = std::atoi(argv[5]),
      hasMapping = std::atoi(argv[6]), mode = std::atoi(argv[7]),
      active = std::atoi(argv[8]), automatic = std::atoi(argv[9]),
      pattern = std::atoi(argv[10]);
  Access access;
  Deps deps;
  presonus::surface::GroupsPageState state;
  std::array<ParamInfo, 16> infos;
  Groups groups(state, deps);
  groups.bindAccess(access);
  Mapping mapping;
  std::array<std::unique_ptr<Number>, 7> radios;
  std::array<Observer, 7> observers;
  infos[0] = info(1008);
  infos[1] = info(1009);
  auto *enabled = new Number(infos[0], "enabled");
  auto *autoParam = new Number(infos[1], "automatic");
  groups.add(enabled);
  groups.add(autoParam);
  for (int tag = 0; tag < 7; ++tag) {
    infos[2 + tag] = info(tag);
    radios[tag] = std::make_unique<Number>(infos[2 + tag], std::to_string(tag));
    observers[tag].role = std::to_string(tag);
    radios[tag]->setController(&observers[tag]);
    mapping.values[tag] = radios[tag].get();
  }
  if (mode == -1)
    mapping.values[6] = nullptr;
  auto *mainContainer =
      new Component(automatic ? "autofiltergroup" : "filtergroup");
  auto *slaveContainer =
      new Component(automatic ? "autofiltergroup" : "filtergroup");
  auto *mainGroup = new Component("x");
  auto *slaveGroup = new Component("x");
  mainContainer->addChild(mainGroup);
  slaveContainer->addChild(slaveGroup);
  access.mainRoot.addChild(mainContainer);
  access.slaveRoot.addChild(slaveContainer);
  Component *list[] = {mainGroup};
  state.firstGroups = Core::ConstVector<Component *>(list, 1);
  state.selection = 0;
  state.observedGroup = mainGroup;
  groups.MixerPageComponent::setMixerComponent(&access.main);
  groups.doselect();
  auto *mainFilter = access.ms.filter;
  auto *slaveFilter = access.ss.filter;
  if (!mainFilter || !slaveFilter)
    return 3;
  for (int i = 0; i < 39; ++i)
    mainFilter->setVisible(i, i % 2);
  for (int i = 0; i < 32; ++i)
    slaveFilter->setVisible(i, (i + 1) % 2);
  for (int which = 0; which < 2; ++which) {
    auto *group = which ? slaveGroup : mainGroup;
    int count = which ? 32 : 39;
    for (int i = 0; i < count; ++i) {
      bool present =
          pattern == 0 || (pattern == 1 && i % 5 != 0) ||
          (pattern == 2 && (i == 0 || i == 31 || i == 32 || i == 38));
      if (present) {
        auto pi = info(646 + i);
        group->addParameters(&pi, 1, true);
        group->getParameterByTag(646 + i)->setValue(float((i + which) % 3 - 1),
                                                    false);
      }
    }
    auto pi = info(which ? 678 : 685);
    group->addParameters(&pi, 1, true);
    group->getParameterByTag(pi.tag)->setValue(1, false);
  }
  list[0] = hasGroup ? mainGroup : nullptr;
  state.selection = selected ? 0 : -1;
  state.observedGroup =
      hasGroup && (kind == "filter" || selected) ? mainGroup : nullptr;
  groups.MixerPageComponent::setMixerComponent(hasMixer ? &access.main
                                                        : nullptr);
  access.mv.slave = hasSlave ? &access.secondary : nullptr;
  groups.setMappingController(hasMapping ? &mapping : nullptr);
  access.ms = {};
  access.ss = {};
  for (int tag = 0; tag < 7; ++tag)
    radios[tag]->setValue(tag == 6 ? (mode == 1 ? 1.f : 0.f)
                                   : (active == tag ? 1.f : 0.f),
                          false);
  events.clear();
  capture = true;
  if (kind == "filter")
    groups.updateFilter();
  else
    groups.doselect();
  capture = false;
  std::vector<int> mainBits, slaveBits;
  for (int i = 0; i < 39; ++i)
    mainBits.push_back(mainFilter->sourcePortVisibility().at(i));
  for (int i = 0; i < 32; ++i)
    slaveBits.push_back(slaveFilter->sourcePortVisibility().at(i));
  std::vector<unsigned> mappingBits;
  for (int i = 0; i < 5; ++i) {
    float f = radios[i]->getValue();
    unsigned bits;
    std::memcpy(&bits, &f, 4);
    mappingBits.push_back(bits);
  }
  std::cout << "{\"main\":";
  array(mainBits);
  std::cout << ",\"slave\":";
  array(slaveBits);
  std::cout << ",\"events\":[";
  for (unsigned i = 0; i < events.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << events[i];
  }
  std::cout << "],\"mapping\":";
  array(mappingBits);
  std::cout << ",\"mainFilter\":" << (access.ms.filter != nullptr)
            << ",\"slaveFilter\":" << (access.ss.filter != nullptr)
            << ",\"selectedGroup\":" << (access.ms.selectedGroup != nullptr)
            << "}\n";
}
