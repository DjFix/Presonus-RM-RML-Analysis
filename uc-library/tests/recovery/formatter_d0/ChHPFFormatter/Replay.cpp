#include "presonus/mixer/ChHPFFormatter.hpp"
#include <array>
#include <cinttypes>
#include <cstdint>
#include <cstdio>
#include <cstdlib>

using Presonus::Mixer::ChHPFFormatter;

// Call the actual complete-destructor symbol for the Linux Itanium ABI control.
extern "C" void
completeChHPF(ChHPFFormatter *) asm("_ZN8Presonus5Mixer14ChHPFFormatterD1Ev");

namespace {
struct Deletion {
  std::uintptr_t expected{};
  std::uintptr_t actual{};
  std::size_t size{};
  unsigned count{};
  bool sized{};
};

Deletion *observing = nullptr;

void record(std::uintptr_t address, std::size_t size, bool sized) {
  if (observing == nullptr)
    return;
  if (address != observing->expected || observing->count != 0)
    std::abort();
  observing->actual = address;
  observing->size = size;
  observing->sized = sized;
  ++observing->count;
}

[[gnu::noipa]] void deleteFromBase(Core::Formatter *formatter) {
  delete formatter;
}

[[gnu::noipa]] void destroyComplete(ChHPFFormatter *formatter) {
  completeChHPF(formatter);
}
} // namespace

extern "C" void __real__ZdlPv(void *pointer);
extern "C" void __real__ZdlPvm(void *pointer, std::size_t size);

extern "C" void __wrap__ZdlPv(void *pointer) {
  auto address = reinterpret_cast<std::uintptr_t>(pointer);
  __real__ZdlPv(pointer);
  record(address, 0, false);
}

extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  auto address = reinterpret_cast<std::uintptr_t>(pointer);
  __real__ZdlPvm(pointer, size);
  record(address, size, true);
}

int main() {
  const std::array<ChHPFFormatter *, 2> allocations{new ChHPFFormatter,
                                                    new ChHPFFormatter};
  if (allocations[0] == allocations[1])
    return 1;
  for (unsigned index = 0; index < allocations.size(); ++index) {
    auto *value = allocations[index];
    auto *control = new ChHPFFormatter;
    Deletion negative{reinterpret_cast<std::uintptr_t>(control)};
    observing = &negative;
    destroyComplete(control);
    observing = nullptr;
    if (negative.count != 0)
      return 1;
    ::operator delete(control);

    Deletion positive{reinterpret_cast<std::uintptr_t>(value)};
    observing = &positive;
    deleteFromBase(value);
    observing = nullptr;
    if (positive.count != 1 || positive.actual != positive.expected ||
        positive.size != (positive.sized ? sizeof(ChHPFFormatter) : 0))
      return 1;
    std::printf("%u %" PRIuPTR " %" PRIuPTR " %u %u %zu %zu %" PRIuPTR " %u\n",
                index, positive.expected, positive.actual, positive.count,
                positive.sized, positive.size, sizeof(ChHPFFormatter),
                negative.expected, negative.count);
  }
}
