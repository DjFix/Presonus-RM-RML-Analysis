#include "presonus/DefaultMeterInterpolator.hpp"
#include <array>
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
static void *watched = nullptr;
static unsigned frees = 0;
void operator delete(void *p) noexcept {
  if (p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void
meterD1(DefaultMeterInterpolator *) asm("_ZN24DefaultMeterInterpolatorD1Ev");
int main() {
  constexpr Core::SegmentInterpolator::BreakPoint points[] = {{0.f, 0.f},
                                                              {1.f, 1.f}};
  for (unsigned pattern = 0; pattern != 256; ++pattern) {
    struct Storage {
      alignas(DefaultMeterInterpolator) unsigned char object[sizeof(
          DefaultMeterInterpolator)];
      std::array<unsigned char, 508> tail;
    } storage{};
    storage.tail.fill(static_cast<unsigned char>(pattern));
    auto *meter = new (storage.object) DefaultMeterInterpolator(2, points);
    assert(meter->normalizedToRange(0.5f) == 0.5f);
    watched = meter;
    frees = 0;
    meterD1(meter);
    assert(frees == 0);
    for (auto v : storage.tail)
      assert(v == pattern);
    watched = nullptr;
  }
  std::puts(
      "256 exact DefaultMeterInterpolator D1 cases; real pinned provider "
      "construction/destruction; no self free and external tail preserved");
}
