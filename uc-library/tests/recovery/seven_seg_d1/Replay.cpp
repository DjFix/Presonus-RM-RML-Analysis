#include "presonus/surface_panel/ControlHelpers.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <new>
using C = Presonus::Panel::Control;
using S = Presonus::Panel::SevenSegControl;
using A = presonus::panel::ControlAccess;
static void *watched[5];
static int freed[5];
void operator delete(void *p) noexcept {
  for (int i = 0; i < 5; ++i)
    if (p && p == watched[i])
      ++freed[i];
  std::free(p);
}
struct P : Core::Portable::NumericParam {
  using NumericParam::NumericParam;
  bool contains(Core::Portable::IParamObserver *o) {
    return observerList.contains(o);
  }
};
extern "C" void exactD1(S *) asm("_ZN8Presonus5Panel15SevenSegControlD1Ev");
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1;
  unsigned cases = 0;
  for (int mask = 0; mask < 8; ++mask)
    for (int alias = 0; alias < 2; ++alias) {
      P p(info), q(info), r(info);
      alignas(S) unsigned char storage[sizeof(S)];
      S *s = new (storage) S;
      C other(99);
      P *params[3] = {&p, alias ? &p : &q, alias ? &p : &r};
      for (int i = 0; i < 5; ++i) {
        watched[i] = nullptr;
        freed[i] = 0;
      }
      watched[4] = s;
      if (mask & 1) {
        A::parameter(*s) = params[0];
        params[0]->addObserver(s);
      }
      if (mask & 2) {
        A::altParameter(*s) = params[1];
        params[1]->addObserver(s);
      }
      if (mask & 4) {
        A::tertiaryParameter(*s) = params[2];
        params[2]->addObserver(s);
      }
      s->startTimer(100.f, 1);
      s->startTimer(100.f, 2);
      other.startTimer(100.f, 3);
      auto &ts = A::timers();
      assert(ts.count() == 3);
      for (int i = 0; i < 3; ++i)
        watched[i] = ts.at(i);
      exactD1(s);
      assert(freed[0] == 1 && freed[1] == 1 && freed[2] == 0 && freed[4] == 0);
      assert(ts.count() == 1 && ts.at(0) == watched[2]);
      assert(!p.contains(s) && !q.contains(s) && !r.contains(s));
      other.stopTimer(3);
      assert(freed[2] == 1 && ts.count() == 0);
      // Lifetime has ended: retain storage without reading dead C++ members.
      ++cases;
    }
  std::cout << "PASS " << cases << " D1 observer/timer/storage cases\n";
}
