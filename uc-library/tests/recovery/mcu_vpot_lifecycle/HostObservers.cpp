#include "presonus/McuVpotControl.hpp"
#undef NDEBUG
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>

using Core::Portable::IParamObserver;
using Core::Portable::Parameter;
namespace {
Parameter *subjects[3];
int events[8], eventCount;
bool tracking;
void *watched;
unsigned frees;
} // namespace
extern "C" void realRemove(Parameter *, IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrappedRemove(Parameter *p, IParamObserver *o) asm(
    "__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrappedRemove(Parameter *p, IParamObserver *o) {
  if (tracking) {
    int role = -1;
    for (int i = 0; i != 3; ++i)
      if (p == subjects[i])
        role = i;
    assert(eventCount < 8 && role >= 0);
    events[eventCount++] = role;
  }
  realRemove(p, o);
}
void operator delete(void *p) noexcept {
  if (tracking && p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void
d1(Presonus::McuVpotControl *) asm("_ZN8Presonus14McuVpotControlD1Ev");
extern "C" void
d2(Presonus::McuVpotControl *) asm("_ZN8Presonus14McuVpotControlD2Ev");
struct ParamProbe : Core::Portable::NumericParam {
  using Core::Portable::NumericParam::NumericParam;
  int observers() const { return observerList.count(); }
};
int main() {
  for (int variant = 0; variant != 3; ++variant)
    for (int primary = 0; primary != 2; ++primary)
      for (int pattern = 0; pattern != 5; ++pattern) {
        Core::Portable::ParamInfo info{};
        info.type = Core::Portable::ParamInfo::kFloat;
        info.minValue = -100;
        info.maxValue = 100;
        ParamProbe main(info), style(info), dot(info);
        subjects[0] = &style;
        subjects[1] = &dot;
        subjects[2] = &main;
        auto *c = new Presonus::McuVpotControl(Core::Rect(0, 0, 105, 21),
                                               primary ? &main : nullptr);
        Parameter *a = pattern == 1 || pattern >= 3 ? &style : nullptr;
        Parameter *b = pattern == 2 || pattern == 3
                           ? &dot
                           : (pattern == 4 ? &style : nullptr);
        c->setStyleParameter(a);
        c->setDotParameter(b);
        assert(style.observers() == int(a != nullptr) + int(b == &style));
        assert(dot.observers() == int(b == &dot));
        assert(main.observers() == primary);
        watched = c;
        frees = eventCount = 0;
        tracking = true;
        if (variant == 0)
          delete c;
        else if (variant == 1)
          d1(c);
        else
          d2(c);
        tracking = false;
        assert(style.observers() == 0 && dot.observers() == 0 &&
               main.observers() == 0);
        int i = 0;
        if (a)
          assert(events[i++] == 0);
        if (b)
          assert(events[i++] == (b == &style ? 0 : 1));
        if (primary)
          assert(events[i++] == 2);
        assert(i == eventCount && frees == unsigned(variant == 0));
        std::printf("variant=D%d primary=%d pattern=%d removals=", variant,
                    primary, pattern);
        for (int k = 0; k != eventCount; ++k)
          std::printf("%d,", events[k]);
        std::printf(" actual_frees=%u observer_counts=0,0,0\n", frees);
        if (variant != 0)
          ::operator delete(c);
      }
}
