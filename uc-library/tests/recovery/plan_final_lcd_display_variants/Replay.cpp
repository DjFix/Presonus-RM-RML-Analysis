#include "presonus/panel/lcd_display_control.hpp"
#include <cassert>
#include <cstdio>
#include <new>
using LCD = Presonus::Panel::LCDDisplayControl;
struct Param : Core::Portable::NumericParam {
  using NumericParam::NumericParam;
  int count() const { return observerList.count(); }
};
extern "C" void d0(LCD *) asm("_ZN8Presonus5Panel17LCDDisplayControlD0Ev");
extern "C" void d1(LCD *) asm("_ZN8Presonus5Panel17LCDDisplayControlD1Ev");
static void *target;
static int frees;
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, unsigned long);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p == target)
    ++frees;
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, unsigned long n) {
  if (p == target)
    ++frees;
  __real__ZdlPvm(p, n);
}
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1;
  int cases = 0;
  for (int variant = 0; variant < 2; ++variant)
    for (int pattern = 0; pattern < 4; ++pattern) {
      Param a(info, true), b(info, true), c(info, true);
      alignas(LCD) unsigned char storage[sizeof(LCD)];
      auto *p = variant == 0 ? new LCD(1, 2) : new (storage) LCD(1, 2);
      if (pattern > 0)
        p->setParameter(&a, 0);
      if (pattern == 2) {
        p->setAltParameter(&b);
        p->setTertiaryParameter(&c);
      }
      if (pattern == 3) {
        p->setAltParameter(&a);
        p->setTertiaryParameter(&a);
      }
      assert(a.count() == (pattern == 3 ? 3 : pattern > 0));
      assert(b.count() == (pattern == 2));
      assert(c.count() == (pattern == 2));
      p->startTimer(2.f, 7);
      assert(p->isTimerRunning(7));
      Presonus::Panel::Control other(9);
      other.startTimer(2.f, 8);
      target = p;
      frees = 0;
      (variant == 0 ? d0 : d1)(p);
      assert(frees == (variant == 0));
      assert(a.count() == 0 && b.count() == 0 && c.count() == 0);
      assert(other.isTimerRunning(8));
      for (auto *timer : presonus::panel::ControlAccess::timers())
        assert(timer->control != p);
      a.setValue(.5f);
      b.setValue(.5f);
      c.setValue(.5f);
      target = nullptr;
      ++cases;
    }
  std::printf("%d exact LCDDisplay D0/D1 lifecycle cases, real Control "
              "timer/observer cleanup\n",
              cases);
}
