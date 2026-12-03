#include "presonus/LPFControl.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
static void *watched = nullptr;
static unsigned frees = 0, removes = 0;
static Core::Portable::Parameter *expected = nullptr;
extern "C" void
realRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void
wrapRemove(Core::Portable::Parameter *p, Core::Portable::IParamObserver *o) asm(
    "__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrapRemove(Core::Portable::Parameter *p,
                           Core::Portable::IParamObserver *o) {
  assert(p == expected);
  ++removes;
  realRemove(p, o);
}
void operator delete(void *p) noexcept {
  if (p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void lpfD1(LPFControl *) asm("_ZN10LPFControlD1Ev");
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.minValue = 0.f;
  info.maxValue = 1.f;
  for (int nonnull = 0; nonnull != 2; ++nonnull) {
    Core::Portable::NumericParam parameter(info);
    expected = nonnull ? &parameter : nullptr;
    auto *control = new LPFControl(Core::Rect(), expected);
    watched = control;
    frees = removes = 0;
    lpfD1(control);
    assert(frees == 0 && removes == static_cast<unsigned>(nonnull));
    parameter.setValue(0.5f, true);
    assert(parameter.getValue() == 0.5f);
    ::operator delete(control); // Separate storage cleanup after D1.
    watched = nullptr;
    expected = nullptr;
  }
  std::puts("2 exact LPFControl D1 cases; null/non-null real provider "
            "parameter; actual forwarded observer removal, borrowed parameter "
            "survives; no self free");
}
