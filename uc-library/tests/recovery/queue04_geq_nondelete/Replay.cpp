#include "presonus/mixer/GEQComponent.hpp"
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
#include <string_view>

namespace {
enum Event {
  Release = 1,
  HandlerDestroyed,
  DspCleanup,
  ObjectDeleted,
  SizedDelete
};
Event events[16]{};
std::size_t count = 0;
std::uintptr_t tracked = 0;
bool live = false;

void record(Event event) {
  if (count == 16)
    std::abort();
  events[count++] = event;
}

void deallocate(void *address, Event kind) noexcept {
  if (address && reinterpret_cast<std::uintptr_t>(address) == tracked) {
    if (!live)
      std::abort();
    live = false;
    record(kind);
  }
  std::free(address);
}

class PropertyOwner final : public Core::IPropertyHandler {
public:
  ~PropertyOwner() { record(HandlerDestroyed); }
  void setProperty(const Core::Property &) override { std::abort(); }
  void getProperty(Core::Property &) override { std::abort(); }
  void release() override {
    record(Release);
    delete this;
  }
};

// Component ownership gives an observation from inside the real Dsp cleanup,
// independent of how GEQ disposes the Dsp instance.
class DspChild final : public Core::Portable::Component {
public:
  ~DspChild() override { record(DspCleanup); }
};

std::unique_ptr<Presonus::DspComponent> makeDsp() {
  auto dsp = std::make_unique<Presonus::DspComponent>("geq-dsp", nullptr);
  dsp->coreComponent().addChild(new DspChild);
  return dsp;
}

void printEvents() {
  for (std::size_t i = 0; i < count; ++i)
    std::cout << events[i] << (i + 1 == count ? '\n' : ' ');
}
} // namespace

void *operator new(std::size_t bytes) {
  if (void *p = std::malloc(bytes ? bytes : 1))
    return p;
  throw std::bad_alloc();
}
void operator delete(void *address) noexcept {
  deallocate(address, ObjectDeleted);
}
void operator delete(void *address, std::size_t) noexcept {
  deallocate(address, SizedDelete);
}

using GEQ = Presonus::Mixer::GEQComponent;
extern "C" void destroyD1(GEQ *) asm("_ZN8Presonus5Mixer12GEQComponentD1Ev");
extern "C" void destroyD2(GEQ *) asm("_ZN8Presonus5Mixer12GEQComponentD2Ev");
extern "C" __attribute__((noinline)) void bridgeD1(GEQ *p) { destroyD1(p); }
extern "C" __attribute__((noinline)) void bridgeD2(GEQ *p) { destroyD2(p); }

int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  const std::string_view mode(argv[1]);
  if (mode == "provider-release") {
    Core::IPropertyHandler *handler = new PropertyOwner;
    handler->release();
  } else if (mode == "provider-dsp") {
    makeDsp().reset();
  } else {
    const bool present = mode == "D1-present" || mode == "D2-present";
    const bool d1 = mode == "D1-present" || mode == "D1-null";
    if (!present && mode != "D1-null" && mode != "D2-null")
      return 2;
    void *storage = ::operator new(sizeof(GEQ));
    tracked = reinterpret_cast<std::uintptr_t>(storage);
    live = true;
    auto *handler = present ? new PropertyOwner : nullptr;
    auto *geq =
        ::new (storage) GEQ(GEQ::AdoptLifecycle{}, makeDsp(), handler, "geq");
    if (d1)
      bridgeD1(geq);
    else
      bridgeD2(geq);
    // These are actual release/provider destruction events. Destructor must
    // leave receiver allocation alive; harness disposes raw storage only once.
    if (!live || count != (present ? 3u : 1u))
      return 3;
    if (present && (events[0] != Release || events[1] != HandlerDestroyed ||
                    events[2] != DspCleanup))
      return 4;
    if (!present && events[0] != DspCleanup)
      return 5;
    printEvents();
    std::cout << "receiver-retained\n";
    ::operator delete(storage);
    if (live || events[count - 1] != ObjectDeleted ||
        count != (present ? 4u : 2u))
      return 6;
    std::cout << "harness-freed\n";
    return 0;
  }
  printEvents();
}
