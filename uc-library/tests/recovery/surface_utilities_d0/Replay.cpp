#include "presonus/surface/AudioUtilitiesPage.hpp"
#include "presonus/surface/DAWDialogHandler.hpp"
#include "presonus/surface/FaderUtilitiesPage.hpp"
#include <cstdio>
#include <cstdlib>
#include <new>
#include <type_traits>

namespace {
using Core::Portable::Component;
using Core::Portable::IParamObserver;
using Core::Portable::Parameter;
void *receiver = nullptr;
void *parameters[32]{};
unsigned parameterCount = 0, destroyedParams = 0, freedParams = 0;
unsigned receiverFrees = 0, childCount = 0, childDestructions = 0;
unsigned scalarChildFrees = 0, expectedScalarChildFrees = 0;
void *scalarChildren[2]{};
unsigned nextChild = 0, arrayFrees = 0, expectedArrayFrees = 0;
int events[128]{};
unsigned eventCount = 0;
bool tracking = false;
void require(bool condition) {
  if (!condition)
    std::abort();
}
void event(int value) {
  require(eventCount < 128);
  events[eventCount++] = value;
}
void release(void *pointer) {
  if (tracking && pointer) {
    for (unsigned i = 0; i < parameterCount; ++i)
      if (pointer == parameters[i]) {
        ++freedParams;
        event(300 + static_cast<int>(i));
      }
    for (unsigned i = 0; i < 2; ++i)
      if (pointer == scalarChildren[i]) {
        ++scalarChildFrees;
        event(400 + static_cast<int>(i));
      }
    if (pointer == receiver) {
      require(childDestructions == childCount);
      require(scalarChildFrees == expectedScalarChildFrees);
      require(arrayFrees == expectedArrayFrees);
      require(destroyedParams == parameterCount &&
              freedParams == parameterCount);
      ++receiverFrees;
      event(999);
    }
  }
  std::free(pointer);
}
struct Observer : IParamObserver {
  void *castTo(TypeID) override { return nullptr; }
  void paramChanged(Parameter *p, int message) override {
    if (message != Parameter::kDestroyed)
      return;
    for (unsigned i = 0; i < parameterCount; ++i)
      if (p == parameters[i]) {
        ++destroyedParams;
        event(200 + static_cast<int>(i));
        return;
      }
    std::abort();
  }
};
struct Child : Component {
  static void *operator new[](std::size_t n) { return ::operator new[](n); }
  static void operator delete[](void *p) noexcept {
    ++arrayFrees;
    event(500);
    ::operator delete[](p);
  }
  unsigned id = ++nextChild;
  ~Child() override {
    ++childDestructions;
    event(100 + static_cast<int>(id));
  }
};
const Core::Portable::ParamInfo extra[] = {
    PARAM_TOGGLE(999, "d0OwnedParameter", 0, nullptr, 0)};

template <class T>
void run(const char *name, void (*destroy)(T *), unsigned mask) {
  parameterCount = destroyedParams = freedParams = receiverFrees = 0;
  childCount = childDestructions = scalarChildFrees = nextChild = eventCount =
      0;
  expectedScalarChildFrees = 0;
  arrayFrees = 0;
  expectedArrayFrees = (mask & 2) ? 1 : 0;
  scalarChildren[0] = scalarChildren[1] = nullptr;
  T *object;
  if constexpr (std::is_constructible_v<T, const char *, int>)
    object = new T("D0Fixture", 17);
  else
    object = new T;
  receiver = object;
  Observer observer;
  object->addParameters(extra, 1, false);
  const int count = object->countParameters();
  require(count > 0 && count <= 32);
  parameterCount = static_cast<unsigned>(count);
  for (unsigned i = 0; i < parameterCount; ++i) {
    auto *p = object->getParameterAt(static_cast<int>(i));
    parameters[i] = p;
    p->addObserver(&observer);
  }
  if (mask & 1) {
    auto *child = new Child;
    scalarChildren[0] = child;
    object->addChild(child);
    ++expectedScalarChildFrees;
  }
  if (mask & 2)
    object->addChildren(new Core::Portable::TComponentArray<Child>(2));
  if (mask & 4) {
    auto *child = new Child;
    scalarChildren[1] = child;
    object->addChild(child);
    ++expectedScalarChildFrees;
  }
  childCount = nextChild;
  tracking = true;
  destroy(object);
  tracking = false;
  require(receiverFrees == 1 && childDestructions == childCount);
  require(destroyedParams == parameterCount && freedParams == parameterCount);
  require(scalarChildFrees == expectedScalarChildFrees);
  require(arrayFrees == expectedArrayFrees);
  require(eventCount > 0 && events[eventCount - 1] == 999);
  std::printf("%s mask=%u params=%u child_dtors=%u child_frees=%u "
              "receiver_frees=%u events=",
              name, mask, parameterCount, childDestructions, scalarChildFrees,
              receiverFrees);
  for (unsigned i = 0; i < eventCount; ++i)
    std::printf("%s%d", i ? "," : "", events[i]);
  std::puts("");
  receiver = nullptr;
}
} // namespace
void *operator new(std::size_t n) {
  if (void *p = std::malloc(n ? n : 1))
    return p;
  throw std::bad_alloc();
}
void *operator new[](std::size_t n) { return ::operator new(n); }
void operator delete(void *p) noexcept { release(p); }
void operator delete[](void *p) noexcept { release(p); }
void operator delete(void *p, std::size_t) noexcept { release(p); }
void operator delete[](void *p, std::size_t) noexcept { release(p); }
using DAW = Presonus::Surface::DAWDialogHandler;
using Audio = Presonus::Surface::AudioUtilitiesPage;
using Fader = Presonus::Surface::FaderUtilitiesPage;
extern "C" void dawD0(DAW *) asm("_ZN8Presonus7Surface16DAWDialogHandlerD0Ev");
extern "C" void
audioD0(Audio *) asm("_ZN8Presonus7Surface18AudioUtilitiesPageD0Ev");
extern "C" void
faderD0(Fader *) asm("_ZN8Presonus7Surface18FaderUtilitiesPageD0Ev");
int main() {
  for (unsigned mask = 0; mask < 8; ++mask) {
    run<Core::Portable::Component>(
        "provider", [](Component *v) { delete v; }, mask);
    run<DAW>("DAWDialogHandlerD0", dawD0, mask);
    run<Audio>("AudioUtilitiesPageD0", audioD0, mask);
    run<Fader>("FaderUtilitiesPageD0", faderD0, mask);
  }
}
