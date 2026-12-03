#include "presonus/FocusHelperButton.hpp"
#include <cassert>
#include <csignal>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <new>
using Focus = Presonus::FocusHelperButton;
extern "C" void exactD1(Focus *) asm("_ZN8Presonus17FocusHelperButtonD1Ev");
struct Bitmap : Core::Portable::Bitmap {
  Bitmap() : Core::Portable::Bitmap(4, 4) {}
  int count() const { return useCount; }
  int *counter() { return &useCount; }
};
struct Param : Core::Portable::NumericParam {
  using NumericParam::NumericParam;
  int count() const { return observerList.count(); }
};
// Debugger observes actual live resource counter writes; no provider
// substitution.
extern "C" {
int *focusD1CounterA = nullptr, *focusD1CounterB = nullptr;
int focusD1Case = -1;
__attribute__((noinline)) void focusD1Begin() {
  if (std::getenv("FOCUS_D1_PTRACE")) {
    std::printf("BEGIN %d %p %p\n", focusD1Case, (void *)focusD1CounterA,
                (void *)focusD1CounterB);
    std::fflush(stdout);
    std::raise(SIGSTOP);
  }
  asm volatile("" ::: "memory");
}
__attribute__((noinline)) void focusD1End() {
  if (std::getenv("FOCUS_D1_PTRACE")) {
    std::puts("END");
    std::fflush(stdout);
    std::raise(SIGSTOP);
  }
  asm volatile("" ::: "memory");
}
}
static void *storageTarget;
static Core::Portable::Control *controlTarget;
static Bitmap *aTarget, *bTarget;
static Param *paramTarget;
static int frees, entries, expectedObservers;
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p == storageTarget)
    ++frees;
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  if (p == storageTarget)
    ++frees;
  __real__ZdlPvm(p, n);
}
extern "C" void __real__ZN4Core8Portable7ControlD2Ev(Core::Portable::Control *);
extern "C" void
__wrap__ZN4Core8Portable7ControlD2Ev(Core::Portable::Control *p) {
  if (p == controlTarget) {
    assert(aTarget->count() == 0 && bTarget->count() == 0);
    assert(paramTarget->count() == expectedObservers);
    ++entries;
  }
  __real__ZN4Core8Portable7ControlD2Ev(p);
}
int main() {
  const Core::Portable::ParamInfo info =
      PARAM_FLOAT(1, "focus-D1", 0, 1, 0, 0, 0, 0, 0, 0);
  int cases = 0;
  for (bool parameterPresent : {false, true})
    for (int resources : {0, 1, 2, 3, 4})
      for (int value : {-2, 0, 7}) {
        Bitmap a, b;
        Param parameter(info);
        void *storage = ::operator new(sizeof(Focus));
        auto *object =
            new (storage) Focus(Core::Rect(0, 0, 8, 13),
                                parameterPresent ? &parameter : nullptr, value);
        assert(parameter.count() == int(parameterPresent));
        if (resources == 1 || resources == 3 || resources == 4)
          object->setImage(Core::Portable::BitmapReference(&a));
        if (resources == 2 || resources == 3)
          object->setIcon(Core::Portable::BitmapReference(&b));
        if (resources == 4)
          object->setIcon(Core::Portable::BitmapReference(&a));
        assert(a.count() ==
               (resources == 4 ? 2 : int(resources == 1 || resources == 3)));
        assert(b.count() == int(resources == 2 || resources == 3));
        storageTarget = storage;
        controlTarget = static_cast<Core::Portable::Control *>(object);
        aTarget = &a;
        bTarget = &b;
        paramTarget = &parameter;
        frees = entries = 0;
        expectedObservers = int(parameterPresent);
        focusD1CounterA = a.counter();
        focusD1CounterB = b.counter();
        focusD1Case = cases;
        focusD1Begin();
        exactD1(object);
        focusD1End();
        assert(frees == 0 && entries == 1);
        assert(a.count() == 0 && b.count() == 0 && parameter.count() == 0);
        storageTarget = nullptr;
        controlTarget = nullptr;
        ::operator delete(
            storage); // External D1 storage cleanup, no D0 credit.
        parameter.setValue(
            .5f); // Live parameter must no longer notify ended object.
        std::cout << cases++ << ' ' << parameterPresent << ' ' << resources
                  << ' ' << value << " 0 0 0 0 1\n";
      }
  assert(cases == 30);
}
