#include "presonus/uc/ElementFactory.hpp"
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
extern "C" void
actualFactoryD1(void *) asm("_ZN8Presonus2UC14ElementFactoryD1Ev");
namespace {
bool active = false;
void *arrays[128]{};
int allocated = 0, released = 0;
void (*cleanup)(void *) = nullptr;
void *cleanupArg = nullptr;
int registrations = 0;
void cleanupProbe(void *p) {
  active = true;
  std::puts("cleanup_begin");
  cleanup(p);
  std::printf("cleanup_end %d %d\n", allocated, released);
  active = false;
}
} // namespace
extern "C" void *__real__Znam(std::size_t);
extern "C" void __real__ZdaPv(void *);
extern "C" int __real___cxa_atexit(void (*)(void *), void *, void *);
extern "C" void *__wrap__Znam(std::size_t n) {
  void *p = __real__Znam(n);
  if (active) {
    if (allocated == 128)
      std::abort();
    arrays[allocated++] = p;
  }
  return p;
}
extern "C" void __wrap__ZdaPv(void *p) {
  if (active && p) {
    bool found = false;
    for (int i = 0; i < allocated; ++i)
      if (arrays[i] == p) {
        arrays[i] = nullptr;
        found = true;
        break;
      }
    if (!found)
      std::abort();
    ++released;
  }
  __real__ZdaPv(p);
}
extern "C" int __wrap___cxa_atexit(void (*f)(void *), void *a, void *d) {
  if (active) {
    if (cleanup)
      std::abort();
    cleanup = f;
    cleanupArg = a;
    ++registrations;
    return __real___cxa_atexit(cleanupProbe, a, d);
  }
  return __real___cxa_atexit(f, a, d);
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  active = true;
  if (std::strcmp(argv[1], "local") == 0) {
    {
      Presonus::UC::ElementFactory f;
      std::printf("constructed %d %d\n", allocated, released);
    }
    std::printf("destroyed %d %d\n", allocated, released);
    if (allocated == 0 || allocated != released)
      return 3;
    active = false;
    return 0;
  }
  auto &a = Presonus::UC::ElementFactory::instance();
  int first = allocated;
  auto &b = Presonus::UC::ElementFactory::instance();
  std::printf("singleton %d %d %d %d\n", &a == &b, registrations, first,
              allocated);
  if (&a != &b || registrations != 1 || cleanupArg != &a ||
      cleanup != actualFactoryD1 || first != allocated || first == 0)
    return 4;
  active = false;
  return 0;
}
