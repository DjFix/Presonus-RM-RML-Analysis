#include "presonus/MappablePageComponent.hpp"
#include "presonus/PageComponent.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
static void *lastArray;
static void *events[128];
static int eventCount;
extern "C" void *__real__Znam(unsigned long);
extern "C" void __real__ZdaPv(void *);
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, unsigned long);
extern "C" void *__wrap__Znam(unsigned long n) {
  return lastArray = __real__Znam(n);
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
static int index(void *p) {
  for (int i = 0; i < eventCount; ++i)
    if (events[i] == p)
      return i;
  return -1;
}
extern "C" void
p0(Presonus::PageComponent *) asm("_ZN8Presonus13PageComponentD0Ev");
extern "C" void
p1(Presonus::PageComponent *) asm("_ZN8Presonus13PageComponentD1Ev");
extern "C" void
p2(Presonus::PageComponent *) asm("_ZN8Presonus13PageComponentD2Ev");
extern "C" void m0(Presonus::MappablePageComponent *) asm(
    "_ZN8Presonus21MappablePageComponentD0Ev");
extern "C" void m1(Presonus::MappablePageComponent *) asm(
    "_ZN8Presonus21MappablePageComponentD1Ev");
extern "C" void m2(Presonus::MappablePageComponent *) asm(
    "_ZN8Presonus21MappablePageComponentD2Ev");
int main() {
  for (int variant = 0; variant < 3; ++variant) {
    alignas(Presonus::PageComponent) unsigned char
        storage[sizeof(Presonus::PageComponent)];
    auto *p = variant == 0 ? new Presonus::PageComponent("x", "form", 9)
                           : new (storage)
                                 Presonus::PageComponent("x", "form", 9);
    Core::Portable::ParamInfo info{};
    info.type = Core::Portable::ParamInfo::kFloat;
    info.tag = 17;
    std::strcpy(info.name, "owned");
    info.maxValue = 1;
    p->addParameters(&info, 1, true);
    auto *parameter = p->getParameterAt(0);
    assert(parameter);
    eventCount = 0;
    (variant == 0 ? p0 : variant == 1 ? p1 : p2)(p);
    assert(index(parameter) >= 0);
    assert((index(p) >= 0) == (variant == 0));
    if (variant == 0)
      assert(index(parameter) < index(p));
  }
  for (int variant = 0; variant < 3; ++variant) {
    alignas(Presonus::MappablePageComponent) unsigned char
        storage[sizeof(Presonus::MappablePageComponent)];
    auto *p = variant == 0 ? new Presonus::MappablePageComponent("x")
                           : new (storage) Presonus::MappablePageComponent("x");
    Core::Portable::ParamInfo info{};
    info.type = Core::Portable::ParamInfo::kFloat;
    info.maxValue = 1;
    std::strcpy(info.name, "borrowed");
    Core::Portable::NumericParam original(info, true);
    p->addAlias(1, "a");
    void *aliasBuffer = lastArray;
    auto *a = p->getParameterAt(0);
    assert(a);
    p->addAlias(2, "b");
    auto *b = p->getParameterAt(1);
    assert(b);
    assert(p->connectParameter("a", &original));
    assert(p->connectParameter("b", &original));
    eventCount = 0;
    (variant == 0 ? m0 : variant == 1 ? m1 : m2)(p);
    assert(index(aliasBuffer) >= 0 && index(a) > index(aliasBuffer) &&
           index(b) > index(aliasBuffer));
    assert(index(&original) < 0);
    assert((index(p) >= 0) == (variant == 0));
    original.setValue(.75f);
    assert(original.getValue() == .75f);
  }
  std::puts("six exact Page/Mappable variants: real owned parameter and alias "
            "buffer frees; borrowed original retained");
}
