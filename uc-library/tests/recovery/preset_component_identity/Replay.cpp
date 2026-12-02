#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PresetComponent.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
using Presonus::Panel::PresetComponent;
using Presonus::Panel::PresetNameCache;
namespace presonus::panel {
struct PresetCacheAccess {
  static int count(const PresetNameCache &c) { return c.observers.count(); }
};
} // namespace presonus::panel
namespace {
void *watched = nullptr;
int objectDeletes = 0;
void deallocate(void *p) {
  if (p && p == watched)
    ++objectDeletes;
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
  void ensureNameManager() const override { ++ensured; }
  PresetNameCache *lookupCache(const char *folder) const override {
    assert(!std::strcmp(folder, "fixture"));
    ++looked;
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
        int tokens[3];
        auto *a = reinterpret_cast<PresetNameCache::Delegate *>(&tokens[0]);
        auto *b = reinterpret_cast<PresetNameCache::Delegate *>(&tokens[1]);
        auto *observer =
            reinterpret_cast<PresetNameCache::Delegate *>(&tokens[2]);
        if (position >= -1) {
          if (position == 0)
            p->sourcePortObserveCache(observer);
          cache.addObserver(a);
          if (position == 1)
            p->sourcePortObserveCache(observer);
          cache.addObserver(b);
          if (position == 2)
            p->sourcePortObserveCache(observer);
        }
        services.ensured = services.looked = 0;
        objectDeletes = 0;
        watched = p;
        (dtor == 0 ? d0 : dtor == 1 ? d1 : d2)(p);
        assert(services.ensured == 1 && services.looked == 1);
        assert(presonus::panel::PresetCacheAccess::count(cache) ==
               (position >= -1 ? 2 : 0));
        assert(objectDeletes == (dtor == 0));
        watched = nullptr;
        if (dtor != 0)
          ::operator delete(memory);
        ++completed;
      }
  std::cout << "portable identity lifecycle cases " << completed << '\n';
}
