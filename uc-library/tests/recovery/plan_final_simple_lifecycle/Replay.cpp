#include "presonus/IDAWTimeInfo.hpp"
#include "presonus/IFaderUnit.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <new>

static void *watched = nullptr;
static unsigned frees = 0;
static presonus::dawtime::DispatchState *state = nullptr;
static std::uint32_t expected = 0;
void operator delete(void *p) noexcept {
  if (p == watched) {
    ++frees;
    if (state)
      assert(state->identity == expected);
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void
unitD1(Presonus::IFaderUnit *) asm("_ZN8Presonus10IFaderUnitD1Ev");
extern "C" void
timeD0(Presonus::IDAWTimeInfo *) asm("_ZN8Presonus12IDAWTimeInfoD0Ev");
int main(int argc, char **argv) {
  assert(argc == 2);
  expected = static_cast<std::uint32_t>(std::strtoul(argv[1], nullptr, 0));
  for (unsigned pattern = 0; pattern != 256; ++pattern) {
    struct Storage {
      alignas(Presonus::IFaderUnit) unsigned char object[sizeof(
          Presonus::IFaderUnit)];
      std::array<unsigned char, 508> payload;
    } storage{};
    storage.payload.fill(static_cast<unsigned char>(pattern));
    auto *unit = new (storage.object)
        Presonus::IFaderUnit(Presonus::IFaderUnit::SourcePortTag{});
    watched = unit;
    frees = 0;
    state = nullptr;
    unitD1(unit);
    assert(frees == 0);
    for (auto v : storage.payload)
      assert(v == pattern);
    presonus::dawtime::DispatchState borrowed{};
    borrowed.identity = pattern;
    borrowed.unchanged.fill(static_cast<std::uint8_t>(pattern));
    state = &borrowed;
    auto *time = new Presonus::IDAWTimeInfo(borrowed);
    watched = time;
    frees = 0;
    timeD0(time);
    assert(frees == 1 && borrowed.identity == expected);
    for (auto v : borrowed.unchanged)
      assert(v == pattern);
    watched = nullptr;
    state = nullptr;
  }
  std::puts("512 exact-variant host cases passed; D1 no free; D0 exactly one "
            "actual forwarded free after reset");
}
