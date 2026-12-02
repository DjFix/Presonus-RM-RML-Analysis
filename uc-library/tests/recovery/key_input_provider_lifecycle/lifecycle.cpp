#include "presonus/panel/key_input_provider.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <new>
using Provider = Presonus::Panel::KeyInputProvider;
static void *watched;
static unsigned freed;
extern "C" void __real__ZdlPv(void *) noexcept;
extern "C" void __real__ZdlPvm(void *, std::size_t) noexcept;
extern "C" void __wrap__ZdlPv(void *p) noexcept {
  const bool tracked = p == watched;
  __real__ZdlPv(p);
  if (tracked)
    ++freed;
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t size) noexcept {
  const bool tracked = p == watched;
  __real__ZdlPvm(p, size);
  if (tracked)
    ++freed;
}
struct Probe : Provider {
  static void current(Provider *p) { theInstance = p; }
  static Provider *current() { return theInstance; }
};
struct Delegate : Presonus::Panel::IKeyInputDelegate {
  unsigned calls = 0;
  bool altKeyPressed() const override { return true; }
};
extern "C" void d0(Provider *) asm("_ZN8Presonus5Panel16KeyInputProviderD0Ev");
extern "C" void d1(Provider *) asm("_ZN8Presonus5Panel16KeyInputProviderD1Ev");
int main() {
  for (int variant : {0, 1})
    for (int current : {0, 1, 2}) {
      auto *p = new Probe;
      auto *other = new Probe;
      Delegate delegate;
      presonus::panel::KeyInputProviderAccess::bind(*p, &delegate);
      assert(p->altKeyPressed());
      Probe::current(current == 1 ? p : current == 2 ? other : nullptr);
      watched = p;
      freed = 0;
      if (variant == 0)
        d0(p);
      else
        d1(p);
      assert(Probe::current() == (current == 2 ? other : nullptr));
      assert(freed == (variant == 0 ? 1u : 0u));
      assert(delegate.altKeyPressed());
      if (variant == 1)
        ::operator delete(p);
      watched = nullptr;
      Probe::current(nullptr);
      delete other;
      std::cout << variant << ' ' << current << " PASS\n";
    }
  for (int current : {0, 1, 2}) {
    auto *p = new Probe;
    auto *other = new Probe;
    Delegate delegate;
    presonus::panel::KeyInputProviderAccess::bind(*p, &delegate);
    Probe::current(current == 1 ? p : current == 2 ? other : nullptr);
    watched = p;
    freed = 0;
    Core::Portable::Deletable *base = p;
    delete base;
    assert(freed == 1);
    assert(Probe::current() == (current == 2 ? other : nullptr));
    assert(delegate.altKeyPressed());
    watched = nullptr;
    Probe::current(nullptr);
    delete other;
    std::cout << "virtual " << current << " PASS\n";
  }
}
