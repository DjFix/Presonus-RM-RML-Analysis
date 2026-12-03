#include "presonus/mixer/BeastMixerComponent.hpp"
#include "presonus/mixer/OwnedMixerResources.hpp"
#include "presonus/mixer/StormMixerComponent.hpp"
#include <cassert>
#include <cstdlib>
static bool active, captureTimers;
static void *target, *rootPointer, *channelPointer, *groups[13],
    *subscriptions[2];
static Presonus::DelayTimer *timers[17];
static Core::Portable::Attributes *panic, *baseSnapshot;
static Core::Portable::Parameter *settingsParameter;
static Core::Portable::IParamObserver *muteObserver, *avbObserver;
static unsigned phase, removed, subscriptionFrees, groupFrees, channelFrees,
    parentFrees, timersConstructed, timersDestroyed;
static void *borrowedTarget;
static unsigned borrowedFrees;
static void *aliasBuffers[2];
static unsigned aliasFrees, expectedAliasFrees;
static unsigned failureMode, arrayAttempts, expectedChannels, insertionFrees;
static void *insertionWatch;
void *operator new[](std::size_t n) {
  if (failureMode && ++arrayAttempts == failureMode)
    throw std::bad_alloc();
  void *p = std::malloc(n);
  if (!p)
    throw std::bad_alloc();
  return p;
}
void operator delete[](void *p) noexcept {
  if (active && p)
    for (auto *buffer : aliasBuffers)
      if (p == buffer) {
        assert(phase == 2);
        ++aliasFrees;
      }
  std::free(p);
}
void operator delete[](void *p, std::size_t) noexcept {
  ::operator delete[](p);
}

void operator delete(void *p) noexcept {
  if (p && p == insertionWatch)
    ++insertionFrees;
  if (p && p == borrowedTarget)
    ++borrowedFrees;
  if (active && p) {
    if (p == baseSnapshot) {
      assert(phase == 1 &&
             removed == unsigned(settingsParameter != nullptr) *
                            (1 + unsigned(avbObserver != nullptr)));
      phase = 2;
    }

    for (auto *s : subscriptions)
      if (p == s) {
        assert(phase == 2);
        ++subscriptionFrees;
      }
    for (auto *g : groups)
      if (p == g) {
        assert(phase == 3 && subscriptionFrees == 2);
        ++groupFrees;
      }
    if (p == channelPointer) {
      assert(phase == 3);
      ++channelFrees;
    }
    if (p == target) {
      assert(phase == 3 && groupFrees == 13 &&
             channelFrees == expectedChannels && subscriptionFrees == 2 &&
             timersDestroyed == 17);
      ++parentFrees;
    }
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void realAttributes(Core::Portable::Attributes *) asm(
    "__real__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *) asm(
    "__wrap__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *p) {
  if (active && p == panic) {
    assert(phase == 0);
    phase = 1;
  }
  if (active && p == baseSnapshot) {
    assert(phase == 1 && removed == unsigned(settingsParameter != nullptr) *
                                        (1 + unsigned(avbObserver != nullptr)));
    // Heap-owned polymorphic provider completes at actual delete below.
  }
  realAttributes(p);
}
extern "C" void realComponent(Core::Portable::Component *) asm(
    "__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapComponent(Core::Portable::Component *) asm(
    "__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapComponent(Core::Portable::Component *p) {
  if (active && p == rootPointer) {
    assert(phase == 2 && subscriptionFrees == 2 &&
           aliasFrees == expectedAliasFrees);
    phase = 3;
  }
  realComponent(p);
}
extern "C" void
realRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void
wrapRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrapRemove(Core::Portable::Parameter *p,
                           Core::Portable::IParamObserver *o) {
  if (active && p == settingsParameter) {
    assert(phase == 1 && o == (removed == 0 ? muteObserver : avbObserver));
    ++removed;
  }
  realRemove(p, o);
}
extern "C" void realTimer(Presonus::DelayTimer *,
                          float) asm("__real__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *,
                          float) asm("__wrap__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *p, float value) {
  if (captureTimers) {
    assert(value == 1.f && timersConstructed < 17);
    timers[timersConstructed++] = p;
  }
  realTimer(p, value);
}
extern "C" void
realTimerD1(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
wrapTimerD1(Presonus::DelayTimer *) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void wrapTimerD1(Presonus::DelayTimer *p) {
  if (active)
    for (unsigned i = 0; i < 17; ++i)
      if (p == timers[i]) {
        assert(phase == 3 && i == timersDestroyed);
        ++timersDestroyed;
      }
  realTimerD1(p);
}
struct MuteServices final : presonus::storm_mute_port::Services {
  void refreshSip() override { std::abort(); }
  void activate(unsigned) override { std::abort(); }
  Core::Portable::Component *connectedClient() override { std::abort(); }
  void muteGroupStored(int) override { std::abort(); }
  bool load(presonus::storm_mute_port::Group &) override { std::abort(); }
};
struct Recall final : presonus::scene_port::Recall {
  bool recall(unsigned) const override { std::abort(); }
};
struct AvbServices final : presonus::avb::ListenerServices {
  presonus::avb::Listener *addListener(unsigned long long, unsigned short,
                                       unsigned char) override {
    std::abort();
  }
  void removeListener(presonus::avb::Listener *) override { std::abort(); }
  void setAudioClockToListener(presonus::avb::Listener *) override {
    std::abort();
  }
  void configureStaticTalkerStreams() override { std::abort(); }
  void routeLinkSlotsFromAvb() override { std::abort(); }
  void sendRoutingPacket(const presonus::avb::RoutingPacket &) override {
    std::abort();
  }
};
struct MixerServices final : presonus::mixer_component_port::MixerServices {
  void serverParamChanged(Presonus::Mixer::MixerComponent &,
                          Core::Portable::Parameter *, int) override {
    std::abort();
  }
  Core::Portable::Component &
  parameterComponent(Presonus::Mixer::ChannelComponent &) const override {
    std::abort();
  }
  Presonus::LinkableComponent *
  linkIdentity(Presonus::Mixer::ChannelComponent *) const override {
    std::abort();
  }
  const Core::Portable::IStorageFilter *storageFilter(int, bool) override {
    std::abort();
  }
  void load(const Core::Portable::InputStorage &) override { std::abort(); }
  void save(Core::Portable::OutputStorage &) override { std::abort(); }
  bool muteExcluded(const Presonus::Mixer::ChannelComponent &) const override {
    std::abort();
  }
  Core::Portable::Parameter &
  muteSource(Presonus::Mixer::ChannelComponent &) override {
    std::abort();
  }
  Core::Portable::Parameter &
  muteDestination(Presonus::Mixer::ChannelComponent &) override {
    std::abort();
  }
  Core::Portable::Parameter &
  selection(Presonus::Mixer::ChannelComponent &) override {
    std::abort();
  }
  const char *
  presetType(const Presonus::Panel::PresetComponent &) const override {
    std::abort();
  }
  void command(const char *, const char *, int) override { std::abort(); }
};
extern "C" void d0(Presonus::Mixer::MixerComponent *) asm(
    "_ZN8Presonus5Mixer14MixerComponentD0Ev");
extern "C" void d1(Presonus::Mixer::MixerComponent *) asm(
    "_ZN8Presonus5Mixer14MixerComponentD1Ev");
extern "C" void d2(Presonus::Mixer::MixerComponent *) asm(
    "_ZN8Presonus5Mixer14MixerComponentD2Ev");
extern "C" void storm(Presonus::Mixer::StormMixerComponent *) asm(
    "_ZN8Presonus5Mixer19StormMixerComponentD1Ev");
extern "C" void beast(Presonus::Mixer::BeastMixerComponent *) asm(
    "_ZN8Presonus5Mixer19BeastMixerComponentD1Ev");
static void invoke(unsigned variant, Presonus::Mixer::MixerComponent *p) {
  if (variant == 0)
    d0(p);
  else if (variant == 1)
    d1(p);
  else if (variant == 2)
    d2(p);
  else if (variant == 3)
    storm(static_cast<Presonus::Mixer::StormMixerComponent *>(p));
  else
    beast(static_cast<Presonus::Mixer::BeastMixerComponent *>(p));
}
struct ServerImpl final : Presonus::UC::ServerImplementation {
  explicit ServerImpl(
      std::vector<std::unique_ptr<Presonus::UC::ClientSubscription>> clients)
      : ServerImplementation(std::move(clients)) {}
  int handleEvent(void *, const Presonus::UC::Event &) override {
    std::abort();
  }
};
int main() {
  MixerServices services;
  MuteServices muteServices;
  Recall recall;
  AvbServices avbServices;
  for (unsigned variant = 0; variant < 5; ++variant)
    for (unsigned mode = 0; mode < 3; ++mode)
      for (unsigned failure = 0; failure < 3; ++failure) {
        presonus::storm_mute_port::State muteState(muteServices);
        presonus::avb::ListenerState avbState;
        Core::Portable::ParamInfo info{};
        info.type = Core::Portable::ParamInfo::kFloat;
        info.tag = 5;
        info.maxValue = 1.f;
        Core::Portable::Component settings;
        settings.addParameters(&info, 1);
        auto model = std::make_unique<Presonus::Mixer::MixerComponentBase>();
        if (mode)
          model->sceneSettings = &settings;
        auto state =
            std::make_unique<presonus::mixer_component_port::MixerState>();
        panic = &state->panicMutes;
        panic->set("panic", 42);
        std::vector<std::unique_ptr<Presonus::UC::ClientSubscription>> clients;
        for (unsigned n = 0; n < 2; ++n) {
          auto client =
              std::make_unique<Presonus::UC::ClientSubscription>(n + 1);
          subscriptions[n] = client.get();
          clients.push_back(std::move(client));
        }
        auto implementation = std::make_unique<ServerImpl>(std::move(clients));
        auto mute =
            std::make_unique<Presonus::StormMuteGroupComponent>(muteState);
        captureTimers = true;
        timersConstructed = 0;
        auto scenes = std::make_unique<Presonus::StormMixSceneComponent>(
            recall, presonus::scene_port::OwnedTimersTag{});
        captureTimers = false;
        assert(timersConstructed == 17);
        auto resources = std::make_unique<
            presonus::mixer_component_port::OwnedMixerResources>(
            std::move(model), std::move(state), std::move(implementation),
            std::move(mute), std::move(scenes));
        rootPointer = &resources->root();
        baseSnapshot = resources->model().sipMuteSnapshot;
        baseSnapshot->set("base", 42);
        for (unsigned n = 0; n < 13; ++n)
          groups[n] = resources->root().getChild(n);
        muteObserver = static_cast<Core::Portable::IParamObserver *>(
            resources->root().findChild("mutegroup"));
        settingsParameter = mode ? settings.getParameterByTag(5) : nullptr;
        avbObserver = nullptr;
        if (mode == 2) {
          auto avb = std::make_unique<Presonus::AVB::AvbComponent>(avbState,
                                                                   avbServices);
          avbObserver =
              static_cast<Core::Portable::IParamObserver *>(avb.get());
          resources->addAvb(std::move(avb));
          assert(resources->model().getAvb() ==
                 resources->root().findChild("avb"));
        }
        auto channel = std::make_unique<Presonus::Mixer::ChannelComponent>(
            Presonus::Mixer::ChannelComponent::SourcePortConstruction{});
        channel->setName("owned-channel");
        channelPointer = channel.get();
        insertionWatch = channel.get();
        insertionFrees = 0;
        arrayAttempts = 0;
        failureMode = failure;
        bool inserted = false, threw = false;
        try {
          inserted = resources->addChannel("line", std::move(channel));
        } catch (const std::bad_alloc &) {
          threw = true;
        }
        failureMode = 0;
        assert(threw == (failure == 1));
        assert(inserted == (failure == 0));
        assert(insertionFrees == unsigned(failure == 1));
        insertionWatch = nullptr;
        expectedChannels = failure == 1 ? 0 : 1;
        if (failure == 1)
          channelPointer = nullptr;
        assert(resources->root().findChild("line")->countChildren() ==
               int(expectedChannels));
        assert(resources->state().channels.count() == int(failure == 0));
        aliasBuffers[0] = aliasBuffers[1] = nullptr;
        expectedAliasFrees = 0;
        if (expectedChannels) {
          auto *retained =
              static_cast<Presonus::Mixer::ChannelComponent *>(channelPointer);
          assert(resources->model().inputChannels.add(retained));
          assert(resources->model().mixChannels.add(retained));
          aliasBuffers[0] = resources->model().inputChannels.getItems();
          aliasBuffers[1] = resources->model().mixChannels.getItems();
          expectedAliasFrees = 2;
        }
        aliasFrees = 0;

        Presonus::Mixer::MixerComponent *p =
            variant < 3    ? new Presonus::Mixer::MixerComponent(
                                 std::move(resources), services)
            : variant == 3 ? static_cast<Presonus::Mixer::MixerComponent *>(
                                 new Presonus::Mixer::StormMixerComponent(
                                     Presonus::Mixer::StormMixerComponent::
                                         SourcePortConstruction{},
                                     std::move(resources), services))
                           : static_cast<Presonus::Mixer::MixerComponent *>(
                                 new Presonus::Mixer::BeastMixerComponent(
                                     Presonus::Mixer::BeastMixerComponent::
                                         SourcePortConstruction{},
                                     std::move(resources), services));
        target = p;
        phase = removed = subscriptionFrees = groupFrees = channelFrees =
            parentFrees = timersDestroyed = 0;
        active = true;
        invoke(variant, p);
        assert(parentFrees == unsigned(variant == 0));
        if (variant != 0)
          ::operator delete(p);
        assert(parentFrees == 1);
        active = false;
        target = rootPointer = channelPointer = nullptr;
        settings.getParameterByTag(5)->setValue(0.5f, true);
      }
  for (unsigned variant = 0; variant < 5; ++variant) {
    presonus::mixer_component_port::MixerState state;
    state.panicMutes.set("borrowed", 42);
    Presonus::Mixer::MixerComponent *p =
        variant < 3    ? new Presonus::Mixer::MixerComponent(state, services)
        : variant == 3 ? static_cast<Presonus::Mixer::MixerComponent *>(
                             new Presonus::Mixer::StormMixerComponent(
                                 Presonus::Mixer::StormMixerComponent::
                                     SourcePortConstruction{},
                                 state, services))
                       : static_cast<Presonus::Mixer::MixerComponent *>(
                             new Presonus::Mixer::BeastMixerComponent(
                                 Presonus::Mixer::BeastMixerComponent::
                                     SourcePortConstruction{},
                                 state, services));
    borrowedTarget = p;
    borrowedFrees = 0;
    invoke(variant, p);
    assert(!state.panicMutes.isEmpty() &&
           borrowedFrees == unsigned(variant == 0));
    if (variant != 0)
      ::operator delete(p);
    assert(borrowedFrees == 1);
    borrowedTarget = nullptr;
  }
}
