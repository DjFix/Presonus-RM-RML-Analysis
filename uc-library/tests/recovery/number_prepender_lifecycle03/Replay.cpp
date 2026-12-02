#include "presonus/mixer/NumberPrepender.hpp"
#include <cstdio>
#include <cstring>
#include <initializer_list>
#include <new>

namespace {
void *watched = nullptr;
unsigned calls = 0;
unsigned realFreeCalls = 0;
std::size_t deletedSize = 0;
void *deletedVptr = nullptr;
void *initialVptr = nullptr;
void watch(void *p) {
  watched = p;
  calls = 0;
  realFreeCalls = 0;
  deletedSize = 0;
  std::memcpy(&initialVptr, p, sizeof(initialVptr));
}
} // namespace
extern "C" void __libc_free(void *) noexcept;
extern "C" void free(void *p) noexcept {
  if (p == watched)
    ++realFreeCalls;
  __libc_free(p);
}
extern "C" void realSizedDelete(void *, std::size_t) asm("__real__ZdlPvm");
extern "C" void wrappedSizedDelete(void *p,
                                   std::size_t size) asm("__wrap__ZdlPvm");
extern "C" void wrappedSizedDelete(void *p, std::size_t size) {
  if (p == watched) {
    ++calls;
    deletedSize = size;
    std::memcpy(&deletedVptr, p, sizeof(deletedVptr));
  }
  realSizedDelete(p, size);
}
extern "C" void exactD1(void *) asm("_ZN8Presonus5Mixer15NumberPrependerD1Ev");
extern "C" void exactD0(void *) asm("_ZN8Presonus5Mixer15NumberPrependerD0Ev");
__attribute__((noinline)) void deleteBase(Core::Formatter *p) { delete p; }
int main() {
  using Presonus::Mixer::NumberPrepender;
  for (unsigned prefix : {0u, 42u, 255u}) {
    void *storage = ::operator new(sizeof(NumberPrepender));
    auto *p = new (storage) NumberPrepender(static_cast<std::uint8_t>(prefix));
    watch(p);
    exactD1(p);
    void *after = nullptr;
    std::memcpy(&after, storage, sizeof(after));
    if (calls != 0 || realFreeCalls != 0 || after != initialVptr)
      return 1;
    watched = nullptr;
    ::operator delete(storage);
    std::printf("D1 %u no_free unchanged_vptr\n", prefix);
    for (unsigned mode : {0u, 1u}) {
      p = new NumberPrepender(static_cast<std::uint8_t>(prefix));
      watch(p);
      if (mode == 0)
        exactD0(p);
      else
        deleteBase(p);
      if (calls != 1 || realFreeCalls != 1 ||
          deletedSize != sizeof(NumberPrepender) || deletedVptr != initialVptr)
        return 2;
      watched = nullptr;
      std::printf("%s %u same_receiver actual_sized_delete_and_glibc_free %zu "
                  "unchanged_vptr\n",
                  mode == 0 ? "D0" : "virtual_D0", prefix, deletedSize);
    }
  }
}
