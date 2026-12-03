#include "core/portable/corepersistence.h"
#include "presonus/SLChannel.hpp"
#include "presonus/mixer_state/MixerState.hpp"
#include "presonus/surface/FatChannelClipboard.hpp"
#include <cstring>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

using namespace Core::Portable;
using Presonus::Surface::FatChannelClipboard;
using Trace = std::vector<std::string>;
namespace {
Trace trace;
struct Channel : Presonus::SLChannelBase {
  int id;
  bool failSave = false, failLoad = false;
  ParamInfo infos[4]{};
  Channel(const char *name, int id) : SLChannelBase(name), id(id) {
    const char *names[] = {"pasteSelected", "gain", "mute", "other"};
    const int tags[] = {15001, 218, 217, 219};
    for (int i = 0; i < 4; ++i) {
      std::strncpy(infos[i].name, names[i], sizeof(infos[i].name) - 1);
      infos[i].tag = tags[i];
      infos[i].type = ParamInfo::kFloat;
      infos[i].minValue = -100;
      infos[i].maxValue = 100;
      infos[i].flags = i == 0 ? 0 : ParamInfo::kStorable;
    }
    addParameters(infos, 4);
    getParameterByTag(218)->setValue(id == 99 ? 42 : id);
    getParameterByTag(217)->setValue(id == 99 ? 43 : id + 10);
    getParameterByTag(219)->setValue(id == 99 ? 44 : id + 20);
  }
  bool save(OutputStorage &storage) const override {
    trace.push_back("save:" + std::to_string(id) + ":" +
                    storage.getMode().str());
    const bool result = Component::save(storage);
    return !failSave && result;
  }
  bool load(const InputStorage &storage) override {
    trace.push_back("load:" + std::to_string(id) + ":" +
                    storage.getMode().str());
    const bool result = Component::load(storage);
    return !failLoad && result;
  }
  void paramChanged(Parameter *p, int message) override {
    trace.push_back("changed:" + std::to_string(id) + ":" + p->getName() + ":" +
                    std::to_string(message));
    Component::paramChanged(p, message);
  }
};
struct Groups : Component {
  using Component::Component;
  Component *findChild(const char *name) const override {
    trace.push_back(std::string("group:") + name);
    return Component::findChild(name);
  }
};
struct BridgeFilter : IStorageFilter {
  void *castTo(TypeID type) override {
    return type == IStorageFilter::kTypeID ? static_cast<IStorageFilter *>(this)
                                           : nullptr;
  }
  bool call(int type, const char *name, void *object) const {
    auto *p =
        type == Parameter::kTypeID ? static_cast<Parameter *>(object) : nullptr;
    auto *controller = p ? p->getController() : nullptr;
    std::cout << "FILTER " << type << ' ' << (object != nullptr) << ' '
              << (controller != nullptr) << ' '
              << (Core::Portable::core_cast<Presonus::SLChannelBase>(
                      controller) != nullptr)
              << ' ' << (p ? p->getTag() : 0) << ' ' << (name ? name : "-")
              << std::endl;
    int result = 0;
    std::cin >> result;
    return result != 0;
  }
  bool shouldLoad(int t, const char *n, void *p) const override {
    return call(t, n, p);
  }
  bool shouldSave(int t, const char *n, void *p) const override {
    return call(t, n, p);
  }
};
struct Fixture {
  Component root{"root"}, wrong{"wrong"};
  Groups groups{"groups"};
  Presonus::MixerClientComponentBase mixer{groups};
  Channel source{"source", 99};
  std::vector<Component *> group;
  std::vector<Channel *> channels;
  FatChannelClipboard clipboard;
  int caseID;
  Fixture(int caseID) : caseID(caseID) {
    const char *names[] = {"line", "aux", "fxbus", "main", "mono"};
    for (int i = 0; i < 5; ++i) {
      if (caseID == 3 && (i == 1 || i == 3)) {
        group.push_back(nullptr);
        continue;
      }
      auto *g = new Component(names[i]);
      group.push_back(g);
      groups.addChild(g);
      for (int j = 0; j < 2; ++j) {
        int id = i * 2 + j + 1;
        auto *channel = new Channel(j == 0 ? "a" : "b", id);
        g->addChild(channel);
        channels.push_back(channel);
      }
    }
    clipboard.bindMixerRoot(root, mixer);
    source.failSave = caseID == 5;
    for (auto *c : channels)
      c->failLoad = caseID == 6 && c->id == 1;
    // Exercise Component type/name filtering recursively and matching names.
    source.addChild(new Channel("nested", 98));
    for (auto *c : channels) {
      c->addChild(new Channel("nested", 97));
      c->addChild(new Channel("unmatched", 96));
    }
    select();
    trace.clear();
  }
  Component *owner() {
    return caseID == 0 ? nullptr : caseID == 2 ? &wrong : &root;
  }
  void select() {
    for (auto *c : channels)
      c->getParameterByTag(15001)->setValue(caseID != 4 && c->id % 2 == 1 ? 1
                                                                          : 0);
  }
  Component *groupByID(int id) { return id ? group.at(id - 1) : nullptr; }
  Channel *channelByID(int id) {
    for (auto *c : channels)
      if (c->id == id)
        return c;
    return nullptr;
  }
  void collect(Core::Vector<Component *> &out) {
    if (caseID == 2)
      return;
    for (auto *g : group)
      if (g)
        for (int i = 0; i < g->countChildren(); ++i) {
          auto *c = g->getChild(i);
          auto *p = c->getParameterByTag(15001);
          if (p && p->getValue() > 0.f)
            out.add(c);
        }
  }
  void result(const Core::Vector<Component *> *roster = nullptr) {
    std::cout << "RESULT";
    if (roster) {
      for (int i = 0; i < roster->count(); ++i)
        for (int j = 0; j < 5; ++j)
          if (roster->at(i) == group[j])
            std::cout << ' ' << j + 1;
    } else {
      for (auto *c : channels) {
        std::cout << ' ' << c->id << ':'
                  << c->getParameterByTag(218)->getValue() << ':'
                  << c->getParameterByTag(217)->getValue() << ':'
                  << c->getParameterByTag(219)->getValue();
        auto *nested = c->getChild(0);
        std::cout << ':' << nested->getParameterByTag(218)->getValue() << ':'
                  << c->getChild(1)->getParameterByTag(218)->getValue();
      }
    }
    std::cout << " |";
    for (auto &s : trace)
      std::cout << ' ' << s;
    std::cout << std::endl;
  }
};
} // namespace
int main(int argc, char **argv) {
  if (argc < 3)
    return 2;
  const std::string mode = argv[1];
  const int c = std::stoi(argv[2]);
  if (mode == "filter" || mode == "filter-provider") {
    Component unrelated;
    Presonus::SLChannelBase channel;
    ParamInfo info{};
    info.tag = c;
    NumericParam param(info);
    const int controller = std::stoi(argv[3]);
    param.setController(controller == 2   ? static_cast<Component *>(&channel)
                        : controller == 1 ? &unrelated
                                          : nullptr);
    FatChannelClipboard::CopyPasteFilter filter({});
    const int type = std::stoi(argv[4]);
    const bool object = std::stoi(argv[5]) != 0;
    if (mode == "filter-provider")
      std::cout << "RESULT " << type << ' ' << object << ' '
                << (param.getController() != nullptr) << ' '
                << (core_cast<Presonus::SLChannelBase>(param.getController()) !=
                    nullptr)
                << ' ' << param.getTag() << std::endl;
    else
      std::cout << "RESULT "
                << filter.shouldLoad(type, "gain", object ? &param : nullptr)
                << ' '
                << filter.shouldSave(type, "different",
                                     object ? &param : nullptr)
                << ' ' << (core_cast<IStorageFilter>(&filter) != nullptr)
                << std::endl;
    return 0;
  }
  Fixture f(c);
  if (mode == "init") {
    f.clipboard.portableRoster().add(&f.wrong);
    f.clipboard.init(f.owner());
    f.result(&f.clipboard.portableRoster());
    return 0;
  }
  if (mode == "paste") {
    f.clipboard.init(f.owner());
    f.clipboard.copy(c == 1 ? nullptr : &f.source);
    f.select();
    trace.clear();
    f.clipboard.paste();
    f.result();
    return 0;
  }
  if (mode != "provider")
    return 3;
  BridgeFilter filter;
  DefaultAllocatedAttributes attributes;
  AttributesBuilder builder(attributes);
  std::string command;
  while (std::cin >> command) {
    if (command == "group") {
      int type;
      std::cin >> type;
      auto *g =
          f.mixer.getChannelGroup(static_cast<Presonus::ChannelType>(type));
      int id = 0;
      for (int i = 0; i < 5; ++i)
        if (g && g == f.group[i])
          id = i + 1;
      std::cout << "OK " << id << std::endl;
    } else if (command == "collect") {
      Core::Vector<Component *> selected;
      f.collect(selected);
      std::cout << "OK";
      for (int i = 0; i < selected.count(); ++i)
        std::cout << ' ' << static_cast<Channel *>(selected.at(i))->id;
      std::cout << std::endl;
    } else if (command == "save") {
      std::string mode;
      std::cin >> mode;
      OutputStorage storage(builder, &filter);
      storage.setMode(mode.c_str());
      bool ok = f.source.save(storage);
      std::cout << "OK " << ok << std::endl;
    } else if (command == "load") {
      int id;
      std::string mode;
      std::cin >> id >> mode;
      InputStorage storage(attributes, &filter);
      storage.setMode(mode.c_str());
      bool ok = f.channelByID(id)->load(storage);
      std::cout << "OK " << ok << std::endl;
    } else if (command == "result")
      f.result();
    else if (command == "trace") {
      std::cout << "OK";
      for (auto &s : trace)
        std::cout << ' ' << s;
      std::cout << std::endl;
    } else
      return 4;
  }
}
