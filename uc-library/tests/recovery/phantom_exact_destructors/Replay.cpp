#include "presonus/panel/phantom_power_control.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <new>
#include <string_view>
using Presonus::Panel::Control;
using presonus::panel::ControlAccess;
using Presonus::Panel::PhantomPowerControl;
namespace {
void *watched[3]{};
int freed[3]{};
int events[16]{};
int eventCount = 0;
bool tracking = false;
struct Param : Core::Portable::NumericParam {
  using NumericParam::NumericParam;
  int count() const { return observerList.count(); }
};
Param *params[3]{};
} // namespace
extern "C" void realDelete(void *) noexcept asm("__real__ZdlPv");
extern "C" void realSizedDelete(void *, std::size_t) noexcept
    asm("__real__ZdlPvm");
namespace {
int watchedIndex(void *p) {
  if (tracking && p)
    for (int i = 0; i < 3; ++i)
      if (watched[i] == p)
        return i;
  return -1;
}
void completedDelete(int i) {
  if (i >= 0) {
    ++freed[i];
    events[eventCount++] = i + 1;
  }
}
} // namespace
extern "C" void wrappedDelete(void *) noexcept asm("__wrap__ZdlPv");
extern "C" void wrappedSizedDelete(void *, std::size_t) noexcept
    asm("__wrap__ZdlPvm");
extern "C" void wrappedDelete(void *p) noexcept {
  const int index = watchedIndex(p);
  realDelete(p);
  completedDelete(index);
}
extern "C" void wrappedSizedDelete(void *p, std::size_t size) noexcept {
  const int index = watchedIndex(p);
  realSizedDelete(p, size);
  completedDelete(index);
}
extern "C" void
realRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrappedRemove(
    Core::Portable::Parameter *p,
    Core::Portable::IParamObserver
        *o) asm("__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
                "14IParamObserverE");
extern "C" void wrappedRemove(Core::Portable::Parameter *p,
                              Core::Portable::IParamObserver *o) {
  if (tracking)
    for (int i = 0; i < 3; ++i)
      if (p == params[i]) {
        assert(params[i]->count() == 1);
        events[eventCount++] = 10 + i;
      }
  realRemove(p, o);
  if (tracking)
    for (int i = 0; i < 3; ++i)
      if (p == params[i])
        assert(params[i]->count() == 0);
}
extern "C" void exactD1(PhantomPowerControl *) asm(
    "_ZN8Presonus5Panel19PhantomPowerControlD1Ev");
int main(int argc, char **argv) {
  assert(argc == 3);
  const bool deleting = std::string_view(argv[1]) == "D0";
  const bool rich = std::string_view(argv[2]) == "stateful";
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.minValue = 0;
  info.maxValue = 1;
  info.defaultValue = .5f;
  Param p(info), a(info), t(info);
  params[0] = &p;
  params[1] = &a;
  params[2] = &t;
  auto *c = new PhantomPowerControl(7);
  Control other(8);
  auto &timers = ControlAccess::timers();
  assert(timers.count() == 0);
  if (rich) {
    c->setParameter(&p, 0);
    c->setAltParameter(&a);
    c->setTertiaryParameter(&t);
    assert(p.count() == 1 && a.count() == 1 && t.count() == 1);
    c->startTimer(1.f, 101);
    other.startTimer(1.f, 102);
    c->startTimer(1.f, 103);
    assert(timers.count() == 3);
    watched[0] = timers.at(2);
    watched[1] = timers.at(0);
  }
  watched[2] = c;
  tracking = true;
  if (deleting) {
    Control *base = c;
    delete base;
  } else
    exactD1(c);
  tracking = false;
  assert(freed[0] == int(rich) && freed[1] == int(rich));
  assert(freed[2] == int(deleting));
  assert(p.count() == 0 && a.count() == 0 && t.count() == 0);
  if (rich) {
    assert(timers.count() == 1 && timers.at(0)->control == &other);
    const int expected[] = {1, 2, 10, 11, 12, 3};
    assert(eventCount == 5 + int(deleting));
    for (int i = 0; i < eventCount; ++i)
      assert(events[i] == expected[i]);
    other.stopTimer(102);
  } else
    assert(eventCount == int(deleting));
  if (!deleting)
    ::operator delete(c);
  std::cout << "{\"variant\":\"" << argv[1] << "\",\"state\":\"" << argv[2]
            << "\",\"real_timer_frees\":" << freed[0] + freed[1]
            << ",\"real_object_free_during_variant\":" << freed[2]
            << ",\"provider_observers_remaining\":"
            << p.count() + a.count() + t.count() << ",\"events\":[";
  for (int i = 0; i < eventCount; ++i) {
    if (i)
      std::cout << ',';
    std::cout << events[i];
  }
  std::cout << "],\"passed\":true}\n";
}
