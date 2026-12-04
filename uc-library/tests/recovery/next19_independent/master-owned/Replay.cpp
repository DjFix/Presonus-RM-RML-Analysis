#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "presonus/mixer/MasterSectionComponent.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
static void *parent, *storage;
static Presonus::DelayTimer *timer;
static unsigned vectorFrees, timerDestroyed, children, frees;
static bool capture;
void *operator new[](std::size_t n) {
  void *p = std::malloc(n);
  if (!p)
    throw std::bad_alloc();
  if (capture) {
    assert(storage == nullptr);
    storage = p;
  }
  return p;
}
void operator delete[](void *p) noexcept {
  if (p == storage) {
    assert(timerDestroyed == 0);
    ++vectorFrees;
  }
  std::free(p);
}
void operator delete[](void *p, std::size_t) noexcept {
  ::operator delete[](p);
}
void operator delete(void *p) noexcept {
  if (p == parent) {
    assert(vectorFrees == 1 && timerDestroyed == 1 && children == 3);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void realTimer(Presonus::DelayTimer *,
                          float) asm("__real__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *,
                          float) asm("__wrap__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *p, float value) {
  if (capture) {
    assert(value == 1.f);
    timer = p;
  }
  realTimer(p, value);
}
extern "C" void
realTimerD1(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
wrapTimerD1(Presonus::DelayTimer *) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void wrapTimerD1(Presonus::DelayTimer *p) {
  if (p == timer) {
    assert(vectorFrees == 1);
    ++timerDestroyed;
  }
  realTimerD1(p);
}
struct Child : Core::Portable::Component {
  ~Child() override {
    assert(vectorFrees == 1 && timerDestroyed == 1);
    ++::children;
  }
};
extern "C" void d0(Presonus::Mixer::MasterSectionComponent *) asm(
    "_ZN8Presonus5Mixer22MasterSectionComponentD0Ev");
extern "C" void d1(Presonus::Mixer::MasterSectionComponent *) asm(
    "_ZN8Presonus5Mixer22MasterSectionComponentD1Ev");
extern "C" void d2(Presonus::Mixer::MasterSectionComponent *) asm(
    "_ZN8Presonus5Mixer22MasterSectionComponentD2Ev");
int main() {
  Core::Portable::Component parameters;
  Core::Portable::ParamInfo infos[4]{};
  for (int n = 0; n < 4; ++n) {
    auto &info = infos[n];
    info.type = Core::Portable::ParamInfo::kFloat;
    info.tag = 18 + n;
    info.maxValue = 1.f;
    std::snprintf(info.name, sizeof(info.name), "selector%d", 18 + n);
    parameters.addParameters(&info, 1);
  }
  Presonus::DelayTimer borrowed(1.f);
  presonus::mixer_port::MasterBindings bindings{parameters, {}, borrowed};
  for (auto destroy : {d0, d1, d2}) {
    storage = nullptr;
    timer = nullptr;
    vectorFrees = timerDestroyed = children = frees = 0;
    capture = true;
    auto *p = new Presonus::Mixer::MasterSectionComponent(
        presonus::mixer_port::MasterOwnedLifecycle{}, bindings);
    capture = false;
    parent = p;
    assert(storage && timer);
    auto **items = static_cast<Core::Portable::Parameter **>(storage);
    unsigned n = 0;
    for (int tag : {20, 19, 18, 21})
      assert(items[n++] == parameters.getParameterByTag(tag));
    for (n = 0; n < 3; ++n)
      p->addChild(new Child);
    destroy(p);
    assert(vectorFrees == 1 && timerDestroyed == 1 &&
           frees == unsigned(destroy == d0));
    if (destroy != d0)
      ::operator delete(p);
    assert(frees == 1);
    parent = storage = nullptr;
    timer = nullptr;
    parameters.getParameterByTag(20)->setValue(0.5f, true);
    assert(parameters.getParameterByTag(20)->getValue() == 0.5f);
    borrowed.reset();
  }
}
