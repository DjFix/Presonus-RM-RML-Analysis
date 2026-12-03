#include "presonus/mixer/GeqFreqFormatter.hpp"

#include <cstddef>
#include <cstdint>
#include <cstdio>

using Presonus::Mixer::GeqFreqFormatter;

namespace {
struct Observation {
  std::uintptr_t receiver;
  unsigned releases;
  std::size_t size;
};
Observation observations[4]{};

void record(std::uintptr_t receiver, std::size_t size) {
  for (auto &observation : observations) {
    if (observation.receiver == receiver) {
      ++observation.releases;
      observation.size = size;
    }
  }
}

__attribute__((noinline)) void deleting(Core::Formatter *object) {
  delete object;
}

__attribute__((noinline)) void nondeleting(GeqFreqFormatter *object) {
  object->GeqFreqFormatter::~GeqFreqFormatter();
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);

extern "C" void __wrap__ZdlPv(void *address) {
  const auto receiver = reinterpret_cast<std::uintptr_t>(address);
  __real__ZdlPv(address);
  record(receiver, 0);
}

extern "C" void __wrap__ZdlPvm(void *address, std::size_t size) {
  const auto receiver = reinterpret_cast<std::uintptr_t>(address);
  __real__ZdlPvm(address, size);
  record(receiver, size);
}

int main() {
  GeqFreqFormatter *objects[4]{};
  for (unsigned index = 0; index < 4; ++index) {
    objects[index] = new GeqFreqFormatter;
    observations[index].receiver =
        reinterpret_cast<std::uintptr_t>(objects[index]);
  }
  for (unsigned index = 0; index < 4; ++index) {
    if (index % 2 == 0)
      deleting(objects[index]);
    else
      nondeleting(objects[index]);
  }
  for (const auto &observation : observations)
    std::printf("%zx %u %zu\n", static_cast<std::size_t>(observation.receiver),
                observation.releases, observation.size);
  for (unsigned index = 1; index < 4; index += 2)
    __real__ZdlPv(objects[index]);
  std::printf("%zu\n", sizeof(GeqFreqFormatter));
}
