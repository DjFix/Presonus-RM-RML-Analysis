#ifdef NDEBUG
#error "Canonical replay requires active assertions"
#endif
#include "presonus/StormMuteGroupComponent.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <csignal>
#include <execinfo.h>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unistd.h>
#include <vector>
using namespace Core::Portable;
static void require(bool v) {
  if (!v)
    throw std::runtime_error("storm callback provider mismatch");
}
static std::vector<std::string> trace;
extern "C" void realBase(Presonus::UC::ServerComponent *, Parameter *,
                         int) asm("__real__"
                                  "ZN8Presonus2UC15ServerComponent12paramChange"
                                  "dEPN4Core8Portable9ParameterEi");
extern "C" void wrapBase(Presonus::UC::ServerComponent *, Parameter *,
                         int) asm("__wrap__"
                                  "ZN8Presonus2UC15ServerComponent12paramChange"
                                  "dEPN4Core8Portable9ParameterEi");
extern "C" void wrapBase(Presonus::UC::ServerComponent *c, Parameter *p,
                         int msg) {
  trace.push_back("base");
  realBase(c, p, msg);
}
struct Services : presonus::storm_mute_port::Services {
  std::vector<unsigned> activations;
  int refresh = 0;
  void refreshSip() override { ++refresh; }
  void activate(unsigned i) override {
    activations.push_back(i);
    trace.push_back("recall:" + std::to_string(i));
  }
  Component *connectedClient() override { return nullptr; }
  void muteGroupStored(int) override {}
  bool load(presonus::storm_mute_port::Group &) override { return false; }
};
struct Observer : presonus::storm_mute_port::Observer {
  std::vector<unsigned> dirty;
  int all = 0;
  void allDirty(Presonus::StormMuteGroupComponent &, bool v) override {
    require(!v);
    ++all;
  }
  void groupDirty(Presonus::StormMuteGroupComponent &, unsigned i,
                  bool) override {
    dirty.push_back(i);
    trace.push_back("groupDirty:" + std::to_string(i));
  }
};
int main() {
  std::signal(
      SIGABRT, +[](int) {
        void *frames[40];
        int n = backtrace(frames, 40);
        backtrace_symbols_fd(frames, n, 2);
        _exit(3);
      });
  Services services;
  Observer observer;
  Presonus::Mixer::MixerComponentBase mixer;
  presonus::mute_group_port::MixerData data;
  Presonus::StormMuteGroupComponent c(
      "mute", mixer, data, services,
      presonus::storm_mute_port::OwnedLifecycleTag{});
  c.init();
  auto &s = c.sourcePortState();
  s.observer = &observer;
  // Every switch is a real initialized provider parameter/controller identity.
  for (int tag = 2; tag <= 9; ++tag) {
    auto *p = c.getParameterByTag(tag);
    require(p && p->getController() == &c);
    p->beginEdit();
    require(s.storeTimers[tag - 2].production->isExecuting());
    p->setValue(1, false);
    trace.clear();
    c.paramChanged(p, Parameter::kEdit);
    std::cout << "BOUNDARY " << tag;
    for (const auto &event : trace)
      std::cout << " " << event;
    std::cout << "\n";
    require(services.activations.back() == unsigned(tag - 2));
    require(observer.dirty.back() == unsigned(tag - 2));
    p->endEdit();
    require(!s.storeTimers[tag - 2].production->isExecuting());
  }
  for (int tag = 10; tag <= 17; ++tag) {
    auto *p = c.getParameterByTag(tag);
    p->fromString("", true);
    char text[32]{};
    p->toString(text, sizeof(text));
    require(Core::ConstString(text) == c.createDefaultName(tag - 10));
    p->fromString("user", true);
    p->toString(text, sizeof(text));
    require(Core::ConstString(text) == "user");
  }
  auto *all = c.getParameterByTag(0);
  all->beginEdit();
  require(s.actionTimer.production->isExecuting());
  all->setValue(1, true);
  require(services.activations.back() == 8 && observer.all == 1);
  // Force elapsed provider state, then exercise real recursive edit/changed
  // notifications produced by setValue(0,true) inside kEndEdit.
  presonus::timing::DelayTimerAccess::set(*s.actionTimer.production,
                                          {0, 0, 0, 1, true});
  all->endEdit();
  require(all->getValue() == 0 && !s.actionTimer.production->isExecuting());
  auto *off = c.getParameterByTag(1);
  off->setValue(1, true);
  require(s.delayed.contains(off) && s.releaseTimer.production->isExecuting());
  presonus::timing::DelayTimerAccess::set(*s.releaseTimer.production,
                                          {0, 0, 0, 1, true});
  c.onIdle();
  require(off->getValue() == 0 && s.delayed.isEmpty());
  // Foreign controller path and destroyed removal use real provider observers.
  const ParamInfo foreignInfo =
      PARAM_FLOAT(99, "foreign", 0, 1, 0, 1, "", 0, 0, 0);
  NumericParam foreign(foreignInfo);
  foreign.addObserver(&c);
  foreign.setValue(1, true);
  c.paramChanged(&foreign, Parameter::kDestroyed);
  s.observer = nullptr;
  std::cout << "8 switch/timer paths, 8 names, all-on recursion, all-off "
               "release, foreign/destroyed provider paths passed\n";
}
