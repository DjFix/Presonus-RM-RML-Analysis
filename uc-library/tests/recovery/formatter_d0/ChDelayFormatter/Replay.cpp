#include "presonus/mixer/ChDelayFormatter.hpp"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);

namespace {
struct DeleteObservation {
  std::uintptr_t pointer;
  std::size_t size;
  int unsized;
  int sized;
};

DeleteObservation observation{};
bool capture{};

void require(bool condition) {
  if (!condition)
    std::abort();
}

[[gnu::noinline, gnu::noipa]] void deleteFormatter(Core::Formatter *formatter) {
  delete formatter;
}
} // namespace

extern "C" void __wrap__ZdlPv(void *pointer) {
  if (capture) {
    observation.pointer = reinterpret_cast<std::uintptr_t>(pointer);
    ++observation.unsized;
  }
  __real__ZdlPv(pointer);
}

extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  if (capture) {
    observation.pointer = reinterpret_cast<std::uintptr_t>(pointer);
    observation.size = size;
    ++observation.sized;
  }
  __real__ZdlPvm(pointer, size);
}

int main() {
  using Presonus::Mixer::ChDelayFormatter;
  auto *client = new ChDelayFormatter;
  auto *server = new ChDelayFormatter;
  auto *control = new ChDelayFormatter;
  require(client != server);

  capture = true;
  control->~ChDelayFormatter();
  capture = false;
  require(observation.unsized == 0 && observation.sized == 0);
  ::operator delete(control);
  std::puts("D1 control 0");

  for (auto *formatter : {client, server}) {
    observation = {};
    const auto receiver = reinterpret_cast<std::uintptr_t>(formatter);
    Core::Formatter *base = formatter;
    require(static_cast<void *>(base) == formatter);
    capture = true;
    deleteFormatter(base);
    capture = false;
    require(observation.pointer == receiver);
    require(observation.unsized + observation.sized == 1);
    require(observation.sized == 0 ||
            observation.size == sizeof(ChDelayFormatter));
    std::printf("D0 %ju %ju %d %d %zu\n", std::uintmax_t(receiver),
                std::uintmax_t(observation.pointer), observation.unsized,
                observation.sized, observation.size);
  }
}
