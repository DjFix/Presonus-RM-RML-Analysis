#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PanelComponent.hpp"
#include "presonus/panel/PanelRegistrar.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
using Panel = Presonus::Panel::PanelComponent;
extern "C" void
c1(Panel *, Presonus::Mixer::MixerComponentBase &,
   Presonus::Panel::PanelRegistrar
       &) asm("_ZN8Presonus5Panel14PanelComponentC1ERNS_"
              "5Mixer18MixerComponentBaseERNS0_14PanelRegistrarE");
extern "C" void d1(Panel *) asm("_ZN8Presonus5Panel14PanelComponentD1Ev");
extern "C" void d0(Panel *) asm("_ZN8Presonus5Panel14PanelComponentD0Ev");
namespace {
void *outer = nullptr, *provider = nullptr;
Presonus::DelayTimer *button = nullptr, *encoder = nullptr;
int events[32], count = 0, entries[3]{};
bool capture = false;
void event(int n) {
  if (capture) {
    assert(count < 32);
    events[count++] = n;
  }
}
struct Observer : Core::Portable::ParamObserverBase {
  int destroyed = 0;
  void paramChanged(Core::Portable::Parameter *, int msg) override {
    if (msg == Core::Portable::Parameter::kDestroyed) {
      ++destroyed;
      event(6);
    }
  }
};
struct Child : Core::Portable::Component {
  int &destroyed;
  explicit Child(int &n) : Component("child"), destroyed(n) {}
  ~Child() override {
    ++destroyed;
    event(7);
  }
};
} // namespace
extern "C" void __cyg_profile_func_enter(void *fn, void *)
    __attribute__((no_instrument_function));
extern "C" void __cyg_profile_func_exit(void *, void *)
    __attribute__((no_instrument_function));
extern "C" void __cyg_profile_func_enter(void *fn, void *) {
  if (fn == reinterpret_cast<void *>(&c1))
    ++entries[0];
  if (fn == reinterpret_cast<void *>(&d1))
    ++entries[1];
  if (fn == reinterpret_cast<void *>(&d0))
    ++entries[2];
}
extern "C" void __cyg_profile_func_exit(void *, void *) {}
extern "C" void
realTimer(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
wrapTimer(Presonus::DelayTimer *) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void wrapTimer(Presonus::DelayTimer *p) {
  if (p == button)
    event(1);
  if (p == encoder)
    event(2);
  realTimer(p);
}
extern "C" void realCore(Core::Portable::Component *) asm(
    "__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapCore(Core::Portable::Component *) asm(
    "__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrapCore(Core::Portable::Component *p) {
  if (p == provider)
    event(3);
  realCore(p);
}
void operator delete(void *p) noexcept {
  if (p == outer)
    event(5);
  if (p == provider)
    event(4);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
int main(int argc, char **argv) {
  assert(argc == 3);
  bool deleting = std::strcmp(argv[1], "d0") == 0;
  assert(deleting || std::strcmp(argv[1], "d1") == 0);
  bool filled = std::atoi(argv[2]);
  Presonus::Mixer::MixerComponentBase mixer;
  presonus::panel_binding::PanelRegistrarPortState registrarState;
  Presonus::Panel::PanelRegistrar registrar(registrarState);
  Observer observer;
  int children = 0;
  outer = ::operator new(sizeof(Panel));
  auto *p = static_cast<Panel *>(outer);
  c1(p, mixer, registrar);
  auto &s = p->portableState();
  provider = &s.component;
  button = &s.buttonTimer;
  encoder = &s.encoderTimer;
  assert(s.ownedComponent.get() == provider);
  assert(s.mixer == &mixer && s.registrar == &registrar && !s.active);
  assert(std::strcmp(s.component.getName(), "panel") == 0 &&
         s.component.feedbackNeeded());
  assert(
      (s.embeddedHandlerState == std::array<std::int32_t, 5>{30, 0, -1, 0, 0}));
  for (auto *t : {button, encoder}) {
    auto state = presonus::timing::DelayTimerAccess::get(*t);
    assert(state.start == 0 && state.duration == 1000 && state.elapsed == 0 &&
           !state.executing && state.reciprocal == 1.f / 1000.f);
  }
  if (filled) {
    static const Core::Portable::ParamInfo info =
        PARAM_TOGGLE(77, "lifecycle", 0, nullptr, 0);
    s.component.addParameters(&info, 1);
    s.component.getParameterByTag(77)->addObserver(&observer);
    s.component.addChild(new Child(children));
  }
  capture = true;
  if (deleting)
    d0(p);
  else
    d1(p);
  capture = false;
  assert(entries[0] == 1 && entries[deleting ? 2 : 1] >= 1);
  assert(observer.destroyed == int(filled) && children == int(filled));
  const int expectedEmpty[] = {1, 2, 3, 4, 5};
  const int expectedFilled[] = {1, 2, 3, 7, 6, 4, 5};
  const int *expected = filled ? expectedFilled : expectedEmpty;
  const int wanted = (filled ? 7 : 5) - !deleting;
  assert(count == wanted);
  for (int i = 0; i < count; ++i)
    assert(events[i] == expected[i]);
  std::printf("ENTRY C1 %d D1 %d D0 %d\n", entries[0], entries[1], entries[2]);
  std::printf("STATE panel feedback1 timers1000 reciprocal0.001 "
              "handler30,0,-1,0,0 borrowed1\n");
  std::printf("TRACE");
  for (int i = 0; i < count; ++i)
    std::printf(" %d", events[i]);
  std::puts("");
  if (!deleting)
    ::operator delete(outer);
  outer = provider = nullptr;
}
