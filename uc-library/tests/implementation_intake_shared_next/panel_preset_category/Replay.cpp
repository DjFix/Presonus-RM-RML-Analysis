#include "presonus/panel/ChannelPresetComponent.hpp"
#include "presonus/panel/PresetComponent.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>

using Presonus::Panel::PresetComponent;
namespace {
void *watched = nullptr;
unsigned frees = 0;
void require(bool ok) {
  if (!ok)
    std::abort();
}
void release(void *p) {
  if (watched && p == watched)
    ++frees;
  std::free(p);
}
struct Services final : presonus::panel::PresetApplicationServices {
  Presonus::Panel::PresetNameCache *cache = nullptr;
  mutable unsigned selected = 0, notified = 0, cleanup = 0;
  int selectedSlot(const PresetComponent &) const override {
    ++selected;
    return 7;
  }
  bool slotEmpty(const PresetComponent &, unsigned) const override {
    std::abort();
  }
  void slotFileName(Core::CString256 &, const PresetComponent &,
                    unsigned) const override {
    std::abort();
  }
  const char *presetFolder(const PresetComponent &) const override {
    return "";
  }
  void ensureNameManager() const override { ++cleanup; }
  Presonus::Panel::PresetNameCache *lookupCache(const char *) const override {
    return cache;
  }
  bool hasSelectedSlotParameter(const PresetComponent &) const override {
    std::abort();
  }
  void presetInfo(Core::CString64 &, Core::CString32 &, int,
                  const char *) const override {
    std::abort();
  }
  const char *emptyNameMarker() const override { std::abort(); }
  void updateSelection(PresetComponent &) override { std::abort(); }
  int recallAttributes(PresetComponent &, Core::Portable::Attributes &,
                       bool) override {
    std::abort();
  }
  void notifyDelegate(PresetComponent::Delegate *, const PresetComponent &,
                      int s, bool stored) const override {
    require(s == 7 && stored);
    ++notified;
  }
};
} // namespace
extern "C" const char *
category(Presonus::Panel::ChannelPresetComponent *,
         int) asm("_ZN8Presonus5Panel22ChannelPresetComponent11getCategoryEi");
struct Sink : Presonus::Panel::PresetNameCache::ObserverSink {
  void changed(Presonus::Panel::PresetNameCache::Delegate *,
               Presonus::Panel::PresetNameCache &, int, const char *,
               const char *) override {}
  void rebuilt(Presonus::Panel::PresetNameCache::Delegate *,
               Presonus::Panel::PresetNameCache &) override {}
};
int main(int argc, char **argv) {
  require(argc == 4);
  int slot = std::stoi(argv[2]);
  Sink sink;
  Core::Portable::FileName folder(
      "evidence/recovery/2026-12-03/implementation-intake-plan-final/work/"
      "panel_lifecycles/preset_leaves/empty");
  Presonus::Panel::PresetNameCache cache("channel", folder, 2, 0, sink);
  cache.rebuild();
  cache.cachePreset("Name", argv[3], 0);
  Services services;
  services.cache = &cache;
  Presonus::Mixer::MixerComponentBase mixer;
  presonus::panel::ChannelPresetState state{
      mixer, Core::ConstVector<Core::Portable::Component *>(nullptr, 0),
      nullptr};
  Presonus::Panel::ChannelPresetComponent target(services, state);
  if (std::string(argv[1]) == "provider") {
    Core::CString64 name;
    Core::CString32 value;
    cache.getPresetInfo(name, value, slot);
    std::cout << value.str() << "\n";
  } else
    std::cout << category(&target, slot) << "\n";
}
