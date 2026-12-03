#include "presonus/surface/DawFxPageComponent.hpp"

#include <array>
#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <iostream>

namespace {
using Core::Portable::Component;
using Core::Portable::ParamInfo;
using Presonus::Surface::DawFxPageComponent;

enum Allocation { Receiver, Child, Parameter };
std::array<std::uintptr_t, 3> allocations{};
std::array<int, 3> frees{};
std::array<int, 3> order{};
int sequence = 0;
int childDestructions = 0;
const char *receiverDelete = nullptr;

void recordReturnedDelete(std::uintptr_t memory, const char *overload) {
  for (std::size_t i = 0; i < allocations.size(); ++i) {
    if (allocations[i] && allocations[i] == memory) {
      ++frees[i];
      order[i] = ++sequence;
      if (i == Receiver)
        receiverDelete = overload;
    }
  }
}

class OwnedChild : public Component {
public:
  ~OwnedChild() override { ++childDestructions; }
};

[[gnu::noinline, gnu::noclone]] void dispose(Component *object) {
  delete object;
}

void run(bool populated) {
  allocations = {};
  frees = {};
  order = {};
  sequence = 0;
  childDestructions = 0;
  receiverDelete = nullptr;

  std::array<unsigned, 16> *guard = new std::array<unsigned, 16>;
  guard->fill(0x12345678);
  auto *page = new DawFxPageComponent(nullptr, {});
  allocations[Receiver] = reinterpret_cast<std::uintptr_t>(page);
  if (populated) {
    auto *child = new OwnedChild;
    allocations[Child] = reinterpret_cast<std::uintptr_t>(child);
    page->addChild(child);
    ParamInfo info{};
    info.type = ParamInfo::kToggle;
    info.tag = 1001;
    info.maxValue = 1;
    std::strcpy(info.name, "page-up");
    page->addParameters(&info, 1, true);
    auto *parameter = page->getParameterByTag(info.tag);
    if (!parameter)
      std::abort();
    allocations[Parameter] = reinterpret_cast<std::uintptr_t>(parameter);
  }

  dispose(page);
  if (frees[Receiver] != 1 || !receiverDelete ||
      frees[Child] != static_cast<int>(populated) ||
      frees[Parameter] != static_cast<int>(populated) ||
      childDestructions != static_cast<int>(populated) ||
      (populated &&
       !(order[Child] < order[Receiver] && order[Parameter] < order[Receiver])))
    std::abort();
  for (unsigned value : *guard)
    if (value != 0x12345678)
      std::abort();
  delete guard;
  std::cout << frees[Receiver] << ' ' << frees[Child] << ' ' << frees[Parameter]
            << ' ' << receiverDelete << '\n';
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);

extern "C" void __wrap__ZdlPv(void *memory) {
  const auto address = reinterpret_cast<std::uintptr_t>(memory);
  __real__ZdlPv(memory);
  recordReturnedDelete(address, "unsized");
}

extern "C" void __wrap__ZdlPvm(void *memory, std::size_t size) {
  const auto address = reinterpret_cast<std::uintptr_t>(memory);
  __real__ZdlPvm(memory, size);
  recordReturnedDelete(address, "sized");
}

int main() {
  run(false);
  run(true);
}
