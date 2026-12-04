#pragma once
#include "presonus/mixer/MixerComponent.hpp"
#include <cstring>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
using namespace Core::Portable;
using namespace Presonus::Mixer;
namespace {
std::vector<std::string> events;
template <class... T> void event(const char *name, T... values) {
  std::ostringstream s;
  s << "[\"" << name << "\"";
  ((s << ',' << values), ...);
  s << ']';
  events.push_back(s.str());
}
const ParamInfo info =
    PARAM_FLOAT(42, "test", -100, 100, 0, 1, nullptr, nullptr, 0, 0);
struct Param : NumericParam {
  float value{};
  int id{};
  explicit Param(int id = 0) : NumericParam(::info), id(id) {}
  float getValue() const override { return value; }
  void setValue(float v, bool edit) override {
    value = v;
    event("set", id, v, int(edit));
  }
};
struct ChannelServices : presonus::mixer::ChannelApplicationServices {
  bool isLinked(const ChannelComponent &) const override { return false; }
  void removeLink(ChannelComponent &) override {}
  ChannelComponent *linkablePair(ChannelComponent &) override {
    return nullptr;
  }
  void faderLocateDirty(ChannelComponent &) override {}
  void coefficientsChanged(ChannelComponent &, bool) override {}
};
struct LinkServices : Presonus::linkable_port::Boundary {
  Presonus::LinkableComponent *query(Presonus::LinkableComponent &,
                                     std::uint32_t) override {
    return nullptr;
  }
  void remove(Presonus::LinkableComponent &) override {}
  void set(Presonus::LinkableComponent &, Presonus::LinkableComponent &,
           bool) override {}
  void master(Presonus::LinkableComponent &,
              Presonus::LinkableComponent &) override {}
};
struct PresetServices : presonus::panel::PresetApplicationServices {
  using P = Presonus::Panel::PresetComponent;
  int selectedSlot(const P &) const override { return 0; }
  bool slotEmpty(const P &, unsigned) const override { return false; }
  void slotFileName(Core::CString256 &, const P &, unsigned) const override {}
  const char *presetFolder(const P &) const override { return ""; }
  void ensureNameManager() const override {}
  Presonus::Panel::PresetNameCache *lookupCache(const char *) const override {
    return nullptr;
  }
  bool hasSelectedSlotParameter(const P &) const override { return false; }
  void presetInfo(Core::CString64 &, Core::CString32 &, int,
                  const char *) const override {}
  const char *emptyNameMarker() const override { return ""; }
  void updateSelection(P &) override {}
  int recallAttributes(P &, Attributes &, bool) override { return 0; }
  void notifyDelegate(P::Delegate *, const P &, int, bool) const override {}
};
struct Services : presonus::mixer_component_port::MixerServices {
  std::vector<std::unique_ptr<ChannelComponent>> channels;
  std::vector<std::unique_ptr<Component>> components;
  std::vector<std::unique_ptr<Presonus::LinkableComponent>> links;
  Param source, destination{1}, select{2};
  bool excluded{};
  int type{}, attrs{};
  int index(const ChannelComponent *p) const {
    for (unsigned i = 0; i < channels.size(); ++i)
      if (channels[i].get() == p)
        return int(i);
    return -1;
  }
  void serverParamChanged(MixerComponent &, Parameter *, int flags) override {
    event("server", flags);
  }
  Component &parameterComponent(ChannelComponent &c) const override {
    int i = index(&c);
    event("lookup", i, 42);
    return *components[i];
  }
  Presonus::LinkableComponent *
  linkIdentity(ChannelComponent *c) const override {
    int i = index(c);
    return i < 0 ? nullptr : links[i].get();
  }
  const IStorageFilter *storageFilter(int selector, bool flag) override {
    event("filter", selector, int(flag));
    return nullptr;
  }
  void load(const InputStorage &storage) override {
    event("load", int(storage.getMode()[0]),
          storage.getAttributes().countAttributes(),
          int(storage.getFilter() == nullptr));
  }
  void save(OutputStorage &storage) override {
    event("save", int(storage.getMode()[0]),
          int(storage.getFilter() == nullptr));
    storage.getWriter().setValue("muted", Core::int64(1));
  }
  bool muteExcluded(const ChannelComponent &) const override {
    return excluded;
  }
  Parameter &muteSource(ChannelComponent &) override { return source; }
  Parameter &muteDestination(ChannelComponent &) override {
    return destination;
  }
  Parameter &selection(ChannelComponent &c) override {
    select.id = index(&c);
    return select;
  }
  const char *
  presetType(const Presonus::Panel::PresetComponent &) const override {
    event("presetType");
    return type == 0 ? nullptr : type == 1 ? "scene" : "other";
  }
  void command(const char *name, const char *key, int value) override {
    if (std::strcmp(name, "StoreAVBScene") || std::strcmp(key, "scene"))
      throw 1;
    event("command", value);
  }
};
struct Releasable : MixerComponent {
  using MixerComponent::MixerComponent;
  ~Releasable() override { event("delete-request"); }
};
} // namespace
