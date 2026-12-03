#include "presonus/StormMixSceneComponent.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <vector>
namespace {
struct Event {
  char kind;
  void *pointer;
};
Event events[1024];
unsigned count;
bool observe;
void *timers[17];
unsigned constructed;
void emit(char kind, void *p) {
  if (observe) {
    assert(count < 1024);
    events[count++] = {kind, p};
  }
}
struct Probe : Presonus::StormMixSceneComponent {
  using StormMixSceneComponent::StormMixSceneComponent;
};
struct Recall : presonus::scene_port::Recall {
  bool recall(unsigned) const override { return false; }
};
} // namespace
extern "C" void realCtor(Presonus::DelayTimer *,
                         float) asm("__real__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapCtor(Presonus::DelayTimer *p,
                         float f) asm("__wrap__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapCtor(Presonus::DelayTimer *p, float f) {
  realCtor(p, f);
  if (observe) {
    assert(constructed < 17);
    timers[constructed++] = p;
    assert(f == 1.f);
    auto s = presonus::timing::DelayTimerAccess::get(*p);
    assert(s.duration == 1000 && !s.executing);
    emit('C', p);
  }
}
extern "C" void
realDtor(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
wrapDtor(Presonus::DelayTimer *p) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void wrapDtor(Presonus::DelayTimer *p) {
  emit('D', p);
  realDtor(p);
}
void operator delete(void *p) noexcept {
  emit('F', p);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept {
  emit('F', p);
  std::free(p);
}
int main(int argc, char **argv) {
  assert(argc == 2);
  const int variant = std::atoi(argv[1]);
  Recall recall;
  count = constructed = 0;
  observe = true;
  Presonus::StormMixSceneComponent *scene =
      variant == 2 ? static_cast<Presonus::StormMixSceneComponent *>(new Probe(
                         recall, presonus::scene_port::OwnedTimersTag{}))
                   : new Presonus::StormMixSceneComponent(
                         recall, presonus::scene_port::OwnedTimersTag{});
  observe = false;
  assert(constructed == 17);
  for (unsigned i = 0; i < 17; ++i)
    for (unsigned j = 0; j < i; ++j)
      assert(timers[i] != timers[j]);
  // Borrowed configuration must never be treated as owner storage.
  Presonus::DelayTimer borrowed(2.f);
  Presonus::DelayTimer *view[] = {&borrowed};
  scene->configureTimers(view, 1);
  count = 0;
  observe = true;
  if (variant == 0)
    delete scene;
  else if (variant == 1)
    scene->StormMixSceneComponent::~StormMixSceneComponent();
  else
    static_cast<Probe *>(scene)->~Probe();
  observe = false;
  unsigned cursor = 0;
  for (unsigned i = 0; i < 17; ++i) {
    assert(events[cursor].kind == 'D' && events[cursor++].pointer == timers[i]);
    assert(events[cursor].kind == 'F' && events[cursor++].pointer == timers[i]);
  }
  unsigned parentFrees = 0;
  for (unsigned i = cursor; i < count; ++i) {
    assert(events[i].pointer != &borrowed);
    for (void *timer : timers)
      assert(events[i].pointer != timer);
    if (events[i].pointer == scene) {
      assert(events[i].kind == 'F');
      ++parentFrees;
    }
  }
  assert(parentFrees == (variant == 0 ? 1u : 0u));
  if (variant != 0)
    ::operator delete(scene);
  std::printf(
      "17 timer ctor/D1/free pairs; parent_free=%u; borrowed_preserved=1\n",
      parentFrees);
}
