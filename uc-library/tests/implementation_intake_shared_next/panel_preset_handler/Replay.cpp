#include "presonus/panel/PresetComponent.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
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
    return nullptr;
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
struct Owner final : PresetComponent {
  bool &destroyed;
  Owner(Services &s, bool &d) : PresetComponent(s), destroyed(d) {}
  ~Owner() override { destroyed = true; }
};
} // namespace
void operator delete(void *p) noexcept { release(p); }
void operator delete(void *p, std::size_t) noexcept { release(p); }
void operator delete[](void *p) noexcept { release(p); }
void operator delete[](void *p, std::size_t) noexcept { release(p); }
// Exact Linux host compiler ABI entry probes for the actual factory object.
// This does not define the incomplete nested class or claim original ARM ABI.
extern "C" void handlerD0(void *) asm(
    "_ZN8Presonus5Panel15PresetComponent24StorageCompletionHandlerD0Ev");
extern "C" void handlerD1(void *) asm(
    "_ZN8Presonus5Panel15PresetComponent24StorageCompletionHandlerD1Ev");
int main(int argc, char **argv) {
  require(argc == 2);
  const int mode = std::atoi(argv[1]);
  require(mode >= 0 && mode <= 2);
  Services services;
  bool destroyed = false;
  {
    Owner owner(services, destroyed);
    int token = 0;
    owner.addDelegate(reinterpret_cast<PresetComponent::Delegate *>(&token));
    auto *handler = owner.createStorageHandler();
    require(handler != nullptr);
    void **vtable = nullptr;
    std::memcpy(&vtable, handler, sizeof(vtable));
    require(vtable[1] == reinterpret_cast<void *>(&handlerD0));
    // Prove production factory captures the live owner before destruction.
    handler->onSaveFileCompleted("offline-fixture");
    require(services.selected == 1 && services.notified == 1);
    services.selected = services.notified = 0;
    watched = handler;
    frees = 0;
    if (mode == 0)
      handlerD0(handler);
    else if (mode == 1)
      handlerD1(handler);
    else
      delete handler;
    require(frees == (mode == 1 ? 0u : 1u));
    require(!destroyed && !services.selected && !services.notified &&
            !services.cleanup);
    if (mode == 1) {
      // Independent raw storage release, outside the measured D1 interval.
      ::operator delete(static_cast<void *>(handler));
      require(frees == 1);
    }
    watched = nullptr;
    owner.presetStored();
    require(services.selected == 1 && services.notified == 1 && !destroyed);
  }
  require(destroyed && services.cleanup == 1);
  std::printf("%d 1 owner-preserved\n", mode);
}
