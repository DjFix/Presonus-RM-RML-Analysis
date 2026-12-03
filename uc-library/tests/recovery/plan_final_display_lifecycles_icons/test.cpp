#include "presonus/IconManager.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <new>
extern "C" void d1(IconManager *) asm("_ZN11IconManagerD1Ev");
extern "C" void *__real__Znam(unsigned long);
extern "C" void __real__ZdaPv(void *);
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, unsigned long);
struct Allocation {
  void *p;
  unsigned long n;
};
static Allocation arrays[256];
static int arrayCount;
static void *events[512];
static int eventCount;
extern "C" void *__wrap__Znam(unsigned long n) {
  void *p = __real__Znam(n);
  arrays[arrayCount++] = {p, n};
  return p;
}
static void record(void *p) {
  if (p)
    events[eventCount++] = p;
}
extern "C" void __wrap__ZdaPv(void *p) {
  record(p);
  __real__ZdaPv(p);
}
extern "C" void __wrap__ZdlPv(void *p) {
  record(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, unsigned long n) {
  record(p);
  __real__ZdlPvm(p, n);
}
static int index(const void *p) {
  for (int i = 0; i < eventCount; ++i)
    if (events[i] == p)
      return i;
  return -1;
}
static void *arrayFor(const void *p) {
  auto q = reinterpret_cast<std::uintptr_t>(p);
  for (int i = arrayCount - 1; i >= 0; --i) {
    auto a = reinterpret_cast<std::uintptr_t>(arrays[i].p);
    if (q >= a && q < a + arrays[i].n)
      return arrays[i].p;
  }
  return nullptr;
}
int main(int argc, char **argv) {
  assert(argc == 2);
  using Core::Portable::FileName;
  alignas(IconManager) unsigned char storage[sizeof(IconManager)];
  auto *m = new (storage) IconManager(FileName(argv[1]));
  m->loadIcons();
  const auto *a = m->getCategory(0);
  const auto *b = m->getCategory(1);
  assert(a && b && a != b);
  assert(a->iconCount() > 0 && b->iconCount() > 0);
  void *av = arrayFor(&a->iconFile(0));
  void *bv = arrayFor(&b->iconFile(0));
  assert(av && bv);
  eventCount = 0;
  d1(m);
  assert(index(av) >= 0 && index(bv) >= 0);
  assert(index(av) < index(a) && index(bv) < index(b));
  assert(index(a) < index(b));
  assert(index(m) < 0);
  assert(eventCount > index(b) + 1);
  IconManager::ChannelCategory borrowed(FileName(argv[1]), true);
  const IconManager::ChannelCategory *roster[]{nullptr, &borrowed};
  m = new (storage) IconManager(
      Core::ConstVector<const IconManager::ChannelCategory *>(roster, 2));
  eventCount = 0;
  d1(m);
  assert(index(&borrowed) < 0);
  assert(borrowed.iconCount() > 0);
  m = new (storage) IconManager(
      Core::ConstVector<const IconManager::ChannelCategory *>(nullptr, 0));
  d1(m);
  std::puts("production loadIcons to exact D1: category vector frees precede "
            "category frees, manager vector follows; borrowed/empty retained");
}
