#include "core/portable/coreparaminfo.h"
#include "presonus/FileMuteGroup.hpp"
#include "presonus/StormMuteGroupComponent.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <new>
namespace {
struct Event {
  char kind;
  void *p;
  void *observer;
};
Event events[4096];
unsigned used;
bool observe;
void emit(char kind, void *p, void *observer = nullptr) {
  if (observe) {
    assert(used < 4096);
    events[used++] = {kind, p, observer};
  }
}
struct Services : presonus::storm_mute_port::Services {
  void refreshSip() override { std::abort(); }
  void activate(unsigned) override { std::abort(); }
  Core::Portable::Component *connectedClient() override { std::abort(); }
  void muteGroupStored(int) override { std::abort(); }
  bool load(presonus::storm_mute_port::Group &) override { std::abort(); }
};
static const Core::Portable::ParamInfo muteInfo =
    PARAM_FLOAT(99, "mute", 0, 1, 0, 1, nullptr, nullptr, 0, 0);
struct Mute : Core::Portable::NumericParam {
  Mute() : NumericParam(muteInfo) {}
  int observers() const { return observerList.count(); }
};
struct Probe : Presonus::StormMuteGroupComponent {
  using StormMuteGroupComponent::StormMuteGroupComponent;
};
} // namespace
void operator delete(void *p) noexcept {
  emit('F', p);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void
timerReal(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
timerWrap(Presonus::DelayTimer *) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void timerWrap(Presonus::DelayTimer *p) {
  emit('D', p);
  timerReal(p);
}
extern "C" void groupReal(Presonus::MuteGroupBase *) asm(
    "__real__ZN8Presonus13MuteGroupBaseD2Ev");
extern "C" void groupWrap(Presonus::MuteGroupBase *) asm(
    "__wrap__ZN8Presonus13MuteGroupBaseD2Ev");
extern "C" void groupWrap(Presonus::MuteGroupBase *p) {
  emit('G', p);
  groupReal(p);
}
extern "C" void
removeReal(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void
removeWrap(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void removeWrap(Core::Portable::Parameter *p,
                           Core::Portable::IParamObserver *o) {
  emit('R', p, o);
  removeReal(p, o);
}
int main(int argc, char **argv) {
  assert(argc == 3);
  int variant = std::atoi(argv[1]), n = std::atoi(argv[2]);
  Services services;
  Presonus::Mixer::MixerComponentBase mixer;
  presonus::mute_group_port::MixerData data;
  std::unique_ptr<Mute> mutes[3];
  for (int i = 0; i < n; ++i) {
    mutes[i] = std::make_unique<Mute>();
    data.allMutes.add(mutes[i].get());
  }
  auto *storm =
      variant == 2 ? static_cast<Presonus::StormMuteGroupComponent *>(new Probe(
                         "mute", mixer, data, services,
                         presonus::storm_mute_port::OwnedLifecycleTag{}))
                   : new Presonus::StormMuteGroupComponent(
                         "mute", mixer, data, services,
                         presonus::storm_mute_port::OwnedLifecycleTag{});
  storm->init();
  auto &state = storm->sourcePortState();
  assert(state.groups.count() == 8 && state.allGroup &&
         state.storeTimers.count() == 8);
  void *groups[9], *timers[8], *switches[8], *groupObservers[8];
  for (int i = 0; i < 8; ++i) {
    groups[i] = &state.groups[i]->implementation;
    timers[i] = state.storeTimers[i].production;
    assert(groups[i] && timers[i]);
    switches[i] = storm->getParameterByTag(i + 2);
    groupObservers[i] = static_cast<Core::Portable::IParamObserver *>(
        static_cast<Presonus::FileMuteGroup *>(
            &state.groups[i]->implementation));
  }
  groups[8] = &state.allGroup->implementation;
  auto *release = state.releaseTimer.production,
       *action = state.actionTimer.production;
  assert(release && action);
  for (int i = 0; i < n; ++i)
    assert(mutes[i]->observers() == 1);
  auto *stormObserver = static_cast<Core::Portable::IParamObserver *>(storm);
  used = 0;
  observe = true;
  if (variant == 0)
    delete storm;
  else if (variant == 1)
    storm->StormMuteGroupComponent::~StormMuteGroupComponent();
  else
    static_cast<Probe *>(storm)->~Probe();
  observe = false;
  unsigned groupIndex = 0, timerIndex = 0, parentFrees = 0, releaseCount = 0,
           actionCount = 0;
  void *ended = nullptr;
  unsigned removedMixer = 0, removedGroups = 0;
  for (unsigned i = 0; i < used; ++i) {
    auto e = events[i];
    if (e.kind == 'R') {
      for (int j = 0; j < n; ++j)
        if (e.p == mutes[j].get() && e.observer == stormObserver) {
          assert(groupIndex == 0 && timerIndex == 0);
          ++removedMixer;
        }
      for (int j = 0; j < 8; ++j)
        if (e.p == switches[j] && e.observer == groupObservers[j]) {
          assert(groupIndex == unsigned(j) && timerIndex == 0);
          ++removedGroups;
        }
      continue;
    }
    if (e.kind == 'G') {
      assert(groupIndex < 9 && e.p == groups[groupIndex] && timerIndex == 0 &&
             ended == nullptr);
      ended = e.p;
      continue;
    }
    if (e.kind == 'D') {
      assert(groupIndex == 9 && ended == nullptr);
      if (timerIndex < 8) {
        assert(e.p == timers[timerIndex]);
        ended = e.p;
      } else if (e.p == release) {
        assert(actionCount == 0);
        ++releaseCount;
      } else if (e.p == action) {
        assert(releaseCount == 1);
        ++actionCount;
      } else
        std::abort();
      continue;
    }
    if (e.kind == 'F') {
      if (ended && e.p == ended) {
        ended = nullptr;
        if (groupIndex < 9)
          ++groupIndex;
        else
          ++timerIndex;
      }
      if (e.p == storm) {
        assert(groupIndex == 9 && timerIndex == 8 && releaseCount == 1 &&
               actionCount == 1);
        ++parentFrees;
      }
    }
  }
  assert(groupIndex == 9 && timerIndex == 8 && ended == nullptr &&
         releaseCount == 1 && actionCount == 1 &&
         parentFrees == unsigned(variant == 0));
  assert(removedMixer == unsigned(n) && removedGroups == 8);
  for (int i = 0; i < n; ++i)
    assert(mutes[i]->observers() == 0);
  if (variant)
    ::operator delete(storm);
  // Existing borrowed state and timer remain independent, alive, and unfreed.
  presonus::storm_mute_port::State borrowed(services);
  presonus::mute_group_port::State groupState;
  Presonus::MuteGroupBase borrowedObject(groupState);
  presonus::storm_mute_port::Group borrowedGroup(borrowedObject);
  borrowed.groups.add(&borrowedGroup);
  Presonus::DelayTimer timer(1.f);
  borrowed.storeTimers.add({&timer, nullptr});
  {
    Presonus::StormMuteGroupComponent legacy(borrowed);
  }
  assert(borrowed.storeTimers[0].production == &timer);
  assert(!timer.isExecuting());
  assert(borrowed.groups.count() == 1 &&
         &borrowed.groups[0]->implementation == &borrowedObject);
  assert(!borrowedObject.validStatus(nullptr));
  std::printf("variant=%d groups=9 timers=8 embedded=2 removed=%d parent=%u "
              "borrowed=1\n",
              variant, n + 8, parentFrees);
}
