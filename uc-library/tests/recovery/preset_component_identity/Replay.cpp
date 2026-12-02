#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PresetComponent.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <string>
#include <vector>
using Presonus::Panel::PresetComponent;
using Presonus::Panel::PresetNameCache;
namespace presonus::panel {
struct PresetCacheAccess {
  static int count(const PresetNameCache &c) { return c.observers.count(); }
  static const auto &items(const PresetNameCache &c) { return c.observers; }
};
struct PresetTestAccess {
  static auto &delegates(PresetComponent &p) { return p.delegates; }
};
} // namespace presonus::panel
namespace {
void *watched = nullptr;
void *delegateArray = nullptr;
PresetNameCache *watchedCache = nullptr;
PresetNameCache::Delegate *identities[4]{};
char events[32];
int eventCount = 0;
int objectDeletes = 0;
bool baseReturned = false;
bool vectorReleased = false;
int snapshot[4]{};
int snapshotCount = 0;
int vectorSnapshot[4]{}, baseSnapshot[4]{};
int vectorCount = 0, baseCount = 0;
void event(char value) {
  assert(eventCount < 31);
  events[eventCount++] = value;
}
int identity(PresetNameCache::Delegate *p) {
  for (int i = 0; i < 4; ++i)
    if (p == identities[i])
      return i;
  std::abort();
}
void takeSnapshot() {
  const auto &items = presonus::panel::PresetCacheAccess::items(*watchedCache);
  snapshotCount = items.count();
  assert(snapshotCount <= 4);
  for (int i = 0; i < snapshotCount; ++i)
    snapshot[i] = identity(items[i]);
}
void deallocate(void *p, bool array = false) {
  if (watched && p) {
    if (p == delegateArray) {
      assert(array);
      vectorReleased = true;
      event('V');
      takeSnapshot();
      vectorCount = snapshotCount;
      for (int i = 0; i < snapshotCount; ++i)
        vectorSnapshot[i] = snapshot[i];
    }
    if (p == watched) {
      assert(!array);
      ++objectDeletes;
      event('D');
    }
  }
  std::free(p);
}
struct Sink : PresetNameCache::ObserverSink {
  void changed(PresetNameCache::Delegate *, PresetNameCache &, int,
               const char *, const char *) override {
    std::abort();
  }
  void rebuilt(PresetNameCache::Delegate *, PresetNameCache &) override {
    std::abort();
  }
};
struct Services : presonus::panel::PresetApplicationServices {
  PresetNameCache *cache = nullptr;
  mutable int ensured = 0, looked = 0;
  int selectedSlot(const PresetComponent &) const override { return 0; }
  bool slotEmpty(const PresetComponent &, unsigned) const override {
    std::abort();
  }
  void slotFileName(Core::CString256 &, const PresetComponent &,
                    unsigned) const override {
    std::abort();
  }
  const char *presetFolder(const PresetComponent &) const override {
    return "fixture";
  }
  void ensureNameManager() const override {
    ++ensured;
    if (watched)
      event('E');
  }
  PresetNameCache *lookupCache(const char *folder) const override {
    assert(!std::strcmp(folder, "fixture"));
    ++looked;
    if (watched)
      event('L');
    return cache;
  }
  bool hasSelectedSlotParameter(const PresetComponent &) const override {
    return false;
  }
  void presetInfo(Core::CString64 &, Core::CString32 &, int,
                  const char *) const override {
    std::abort();
  }
  const char *emptyNameMarker() const override { return "empty"; }
  void updateSelection(PresetComponent &) override { std::abort(); }
  int recallAttributes(PresetComponent &, Core::Portable::Attributes &,
                       bool) override {
    std::abort();
  }
  void notifyDelegate(PresetComponent::Delegate *, const PresetComponent &, int,
                      bool) const override {
    std::abort();
  }
};
} // namespace
void operator delete(void *p) noexcept { deallocate(p); }
void operator delete(void *p, std::size_t) noexcept { deallocate(p); }
void operator delete[](void *p) noexcept { deallocate(p, true); }
void operator delete[](void *p, std::size_t) noexcept { deallocate(p, true); }
extern "C" void
__real__ZN4Core8Portable9ComponentD2Ev(Core::Portable::Component *);
extern "C" void
__wrap__ZN4Core8Portable9ComponentD2Ev(Core::Portable::Component *p) {
  if (watched && p == watched) {
    assert(vectorReleased);
    event('B');
    takeSnapshot();
    baseCount = snapshotCount;
    for (int i = 0; i < snapshotCount; ++i)
      baseSnapshot[i] = snapshot[i];
  }
  __real__ZN4Core8Portable9ComponentD2Ev(p);
  if (watched && p == watched)
    baseReturned = true;
}
extern "C" void c1(PresetComponent *, const char *, const char *, const char *,
                   Presonus::Mixer::MixerComponentBase
                       &) asm("_ZN8Presonus5Panel15PresetComponentC1EPKcS3_S3_"
                              "RNS_5Mixer18MixerComponentBaseE");
extern "C" void c2(PresetComponent *, const char *, const char *, const char *,
                   Presonus::Mixer::MixerComponentBase
                       &) asm("_ZN8Presonus5Panel15PresetComponentC2EPKcS3_S3_"
                              "RNS_5Mixer18MixerComponentBaseE");
extern "C" void
d0(PresetComponent *) asm("_ZN8Presonus5Panel15PresetComponentD0Ev");
extern "C" void
d1(PresetComponent *) asm("_ZN8Presonus5Panel15PresetComponentD1Ev");
extern "C" void
d2(PresetComponent *) asm("_ZN8Presonus5Panel15PresetComponentD2Ev");
int main() {
  int completed = 0;
  for (int ctor : {1, 2})
    for (int dtor : {0, 1, 2})
      for (int position : {-2, -1, 0, 1, 2}) {
        Sink sink;
        PresetNameCache cache("fixture", Core::Portable::FileName("unused"), 0,
                              0, sink);
        Services services;
        services.cache = position == -2 ? nullptr : &cache;
        Presonus::Mixer::MixerComponentBase mixer;
        mixer.presetApplicationServices = &services;
        void *memory = ::operator new(sizeof(PresetComponent));
        auto *p = static_cast<PresetComponent *>(memory);
        (ctor == 1 ? c1 : c2)(p, "fixture", "Display", "missing-test-formatter",
                              mixer);
        assert(!std::strcmp(p->getName(), "fixture") &&
               p->countParameters() == 4);
        assert(p->getParameterByTag(0)->getFormatter() == nullptr);
        auto *text = Core::Portable::StringParam::cast(p->getParameterByTag(2));
        assert(text && !std::strcmp(text->getText(), "Display"));
        int tokens[4];
        for (int i = 0; i < 4; ++i)
          identities[i] =
              reinterpret_cast<PresetNameCache::Delegate *>(&tokens[i]);
        for (int i = 0; i < 3; ++i) {
          if (position == i)
            p->sourcePortObserveCache(identities[3]);
          else
            cache.addObserver(identities[i]);
        }
        // Force actual production delegate-vector backing release observation.
        p->addDelegate(
            reinterpret_cast<PresetComponent::Delegate *>(&tokens[0]));
        delegateArray =
            presonus::panel::PresetTestAccess::delegates(*p).getItems();
        assert(delegateArray);
        watchedCache = &cache;
        eventCount = 0;
        vectorReleased = false;
        baseReturned = false;
        snapshotCount = 0;
        services.ensured = services.looked = 0;
        objectDeletes = 0;
        watched = p;
        (dtor == 0 ? d0 : dtor == 1 ? d1 : d2)(p);
        assert(services.ensured == 1 && services.looked == 1);
        assert(presonus::panel::PresetCacheAccess::count(cache) ==
               (position >= 0 ? 2 : 3));
        assert(objectDeletes == (dtor == 0));
        assert(vectorReleased);
        takeSnapshot();
        std::cout << ctor << '|' << dtor << '|' << position << '|';
        for (int i = 0; i < snapshotCount; ++i)
          std::cout << snapshot[i];
        std::cout << '|';
        for (int i = 0; i < eventCount; ++i)
          std::cout << events[i];
        std::cout << '|' << objectDeletes << '|';
        for (int i = 0; i < vectorCount; ++i)
          std::cout << vectorSnapshot[i];
        std::cout << '|';
        for (int i = 0; i < baseCount; ++i)
          std::cout << baseSnapshot[i];
        std::cout << '|' << baseReturned << '\n';
        watched = nullptr;
        if (dtor != 0)
          ::operator delete(memory);
        ++completed;
      }
  assert(completed == 30);
}
