#include "presonus/mixer/ChGainFormatter.hpp"

#include <cstddef>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <new>

using Presonus::Mixer::ChGainFormatter;

namespace {
struct Observation {
  std::uintptr_t expected = 0;
  unsigned count = 0;
  std::size_t sizedArgument = 0;
  bool sized = false;
} observation;

void record(void *pointer, bool sized, std::size_t bytes) {
  if (!observation.expected)
    return;
  if (reinterpret_cast<std::uintptr_t>(pointer) != observation.expected ||
      observation.count != 0 || (sized && bytes != sizeof(ChGainFormatter)))
    std::abort();
  observation.sized = sized;
  observation.sizedArgument = bytes;
}

[[gnu::noipa]] void destroy(Core::Formatter *formatter) { delete formatter; }

void printObservation() {
  const auto captured = observation;
  observation = {};
  std::cout << captured.expected << ' ' << captured.count << ' '
            << captured.sized << ' ' << captured.sizedArgument << '\n';
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __wrap__ZdlPv(void *pointer) {
  record(pointer, false, 0);
  __real__ZdlPv(pointer);
  if (observation.expected)
    ++observation.count;
}

extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t bytes) {
  record(pointer, true, bytes);
  __real__ZdlPvm(pointer, bytes);
  if (observation.expected)
    ++observation.count;
}

int main() {
  auto *first = new ChGainFormatter;
  auto *second = new ChGainFormatter;
  void *storage = ::operator new(sizeof(ChGainFormatter));
  auto *control = new (storage) ChGainFormatter;

  observation.expected = reinterpret_cast<std::uintptr_t>(control);
  control->~ChGainFormatter();
  if (observation.count != 0)
    return 1;
  printObservation();
  ::operator delete(storage);

  for (Core::Formatter *value : {first, second}) {
    observation.expected = reinterpret_cast<std::uintptr_t>(value);
    destroy(value);
    if (observation.count != 1)
      return 1;
    printObservation();
  }
}
