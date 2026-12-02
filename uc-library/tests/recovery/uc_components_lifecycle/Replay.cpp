#include "presonus/uc/ClientComponent.hpp"
#include "presonus/uc/ServerComponent.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <new>
using namespace Core::Portable;
static void *receiver;
static int freed, children, parameters, arrays;
static bool populated;
extern "C" void __real__ZdlPv(void *);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p == receiver) {
    assert(!populated || (children == 3 && parameters == 1 && arrays == 1));
    ++freed;
  }
  __real__ZdlPv(p);
}
void operator delete(void *p, std::size_t) noexcept { __wrap__ZdlPv(p); }
class Child : public Component {
public:
  ~Child() override { ++::children; }
};
class Array : public TComponentArray<Child> {
public:
  Array() : TComponentArray<Child>(2) {}
  ~Array() override {
    assert(children == 1);
    ++arrays;
  }
};
class Observer : public IParamObserver {
public:
  void *castTo(int) override { return nullptr; }
  void paramChanged(Parameter *, int msg) override {
    if (msg == Parameter::kDestroyed) {
      assert(children == 3 && arrays == 1);
      ++parameters;
    }
  }
};
extern "C" void clientD0(void *) asm("_ZN8Presonus2UC15ClientComponentD0Ev");
extern "C" void clientD1(void *) asm("_ZN8Presonus2UC15ClientComponentD1Ev");
extern "C" void clientD2(void *) asm("_ZN8Presonus2UC15ClientComponentD2Ev");
extern "C" void serverD0(void *) asm("_ZN8Presonus2UC15ServerComponentD0Ev");
extern "C" void serverD1(void *) asm("_ZN8Presonus2UC15ServerComponentD1Ev");
[[gnu::noinline]] void virtualDelete(Component *p) { delete p; }
template <class T>
void run(void (*dtor)(void *), bool deleting, bool full, bool virt) {
  freed = children = parameters = arrays = 0;
  populated = full;
  auto *p = new T;
  Observer observer;
  ParamInfo info{};
  info.type = ParamInfo::kFloat;
  std::strcpy(info.name, "parameter");
  if (full) {
    p->addChild(new Child);
    p->addChildren(new Array);
    p->addParameters(&info, 1);
    p->getParameterAt(0)->addObserver(&observer);
  }
  receiver = p;
  if (virt)
    virtualDelete(p);
  else
    dtor(p);
  assert(freed == int(deleting));
  assert(children == (full ? 3 : 0));
  assert(parameters == int(full) && arrays == int(full));
  receiver = nullptr;
  if (!deleting)
    ::operator delete(p);
}
int main() {
  for (bool full : {false, true}) {
    run<Presonus::UC::ClientComponent>(clientD0, true, full, false);
    run<Presonus::UC::ClientComponent>(clientD1, false, full, false);
    run<Presonus::UC::ClientComponent>(clientD2, false, full, false);
    run<Presonus::UC::ServerComponent>(serverD0, true, full, false);
    run<Presonus::UC::ServerComponent>(serverD1, false, full, false);
    run<Presonus::UC::ClientComponent>(clientD0, true, full, true);
    run<Presonus::UC::ServerComponent>(serverD0, true, full, true);
  }
  std::cout << "14 lifecycle cases passed\n";
}
