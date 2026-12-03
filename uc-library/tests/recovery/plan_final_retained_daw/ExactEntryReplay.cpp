#include "presonus/DAWTimeInfo.hpp"
#include <array>
#include <cstdlib>
#include <iostream>
#include <new>

namespace {
using TimeInfo = Presonus::DAWTimeInfo;
std::array<void *, 64> allocations{};
bool capture = false;
int live = 0;
void *receiver = nullptr;
int receiverFrees = 0;
void *tempoArray = nullptr;
void *signatureArray = nullptr;
int arraysFreed = 0;
bool wrongOrder = false;
int derivedConstructed = 0;
int derivedDestroyed = 0;

void require(bool condition) {
  if (!condition)
    std::abort();
}
void reset(void *storage) {
  allocations.fill(nullptr);
  live = receiverFrees = arraysFreed = 0;
  receiver = storage;
  tempoArray = signatureArray = nullptr;
  wrongOrder = false;
}
void verifyLive(const TimeInfo &value) {
  require(value.isMusicalDisplay() == 0);
  Core::CStringBuffer<32> text;
  value.makeTimeCodeString(text, 0.0);
  require(std::string(text.str()) == "00:00:00.000");
  require(live > 0);
}
void verifyDestroyed() {
  require(live == 0 && receiverFrees == 0);
  require(arraysFreed == 2 && !wrongOrder);
}
} // namespace

void *operator new(std::size_t size) {
  void *pointer = std::malloc(size ? size : 1);
  if (!pointer)
    throw std::bad_alloc();
  if (capture) {
    auto slot = allocations.begin();
    while (slot != allocations.end() && *slot)
      ++slot;
    require(slot != allocations.end());
    *slot = pointer;
    ++live;
    if (size == 64 * sizeof(TimeInfo::TempoMap::Item))
      tempoArray = pointer;
    if (size == 16 * sizeof(TimeInfo::TimeSignatureMap::Item))
      signatureArray = pointer;
  }
  return pointer;
}
void *operator new[](std::size_t size) { return ::operator new(size); }
void operator delete(void *pointer) noexcept {
  if (pointer && pointer == receiver)
    ++receiverFrees;
  if (capture && pointer) {
    if (pointer == tempoArray && ++arraysFreed != 1)
      wrongOrder = true;
    if (pointer == signatureArray && ++arraysFreed != 2)
      wrongOrder = true;
    for (auto &slot : allocations) {
      if (slot == pointer) {
        slot = nullptr;
        --live;
        break;
      }
    }
  }
  std::free(pointer);
}
void operator delete(void *pointer, std::size_t) noexcept {
  ::operator delete(pointer);
}
void operator delete[](void *pointer) noexcept { ::operator delete(pointer); }
void operator delete[](void *pointer, std::size_t) noexcept {
  ::operator delete(pointer);
}

namespace RetainedDawEntry {
// No extra fields/cleanup. Out-of-line bodies force real external base C2/D2
// transfers; the replay adapter inspects their actual object relocations.
class Derived final : public TimeInfo {
public:
  __attribute__((noinline)) Derived();
  __attribute__((noinline)) ~Derived() override;
};
Derived::Derived() : TimeInfo() { ++derivedConstructed; }
Derived::~Derived() { ++derivedDestroyed; }
} // namespace RetainedDawEntry

extern "C" __attribute__((noinline)) TimeInfo *
retained_daw_construct_complete(void *storage) {
  return ::new (storage) TimeInfo;
}
extern "C" void
retained_actual_daw_d1(TimeInfo *) asm("_ZN8Presonus11DAWTimeInfoD1Ev");
extern "C" __attribute__((noinline)) void
retained_daw_destroy_complete(TimeInfo *value) {
  // Exact host compiled D1 on a real complete object constructed above.
  // No virtual D0 dispatch, synthetic cleanup or ARM calling convention claim.
  retained_actual_daw_d1(value);
}
extern "C" __attribute__((noinline)) RetainedDawEntry::Derived *
retained_daw_construct_derived(void *storage) {
  return ::new (storage) RetainedDawEntry::Derived;
}
extern "C" __attribute__((noinline)) void
retained_daw_destroy_derived(RetainedDawEntry::Derived *value) {
  value->RetainedDawEntry::Derived::~Derived();
}

int main() {
  void *storage = ::operator new(sizeof(TimeInfo));
  reset(storage);
  capture = true;
  auto *complete = retained_daw_construct_complete(storage);
  verifyLive(*complete);
  retained_daw_destroy_complete(complete);
  verifyDestroyed();
  capture = false;
  ::operator delete(storage);
  require(receiverFrees == 1);
  receiver = nullptr;
  std::cout << "complete C1 D1: maps freed in order; receiver free only after "
               "destructor\n";

  storage = ::operator new(sizeof(RetainedDawEntry::Derived));
  reset(storage);
  capture = true;
  auto *derived = retained_daw_construct_derived(storage);
  require(derivedConstructed == 1);
  verifyLive(*derived);
  retained_daw_destroy_derived(derived);
  require(derivedDestroyed == 1);
  verifyDestroyed();
  capture = false;
  ::operator delete(storage);
  require(receiverFrees == 1);
  receiver = nullptr;
  std::cout << "derived base C2 D2: actual chain executed; maps freed; "
               "receiver free only after destructor\n";
}
