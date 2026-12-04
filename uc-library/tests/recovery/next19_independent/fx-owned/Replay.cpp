#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "core/public/coreproperty.h"
#include "presonus/dsp/SLReverbController.hpp"
#include "presonus/mixer/FXComponent.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
static void *parent, *controller, *handler, *storage;
static Core::Portable::Attributes *attributes;
static unsigned vectorFrees, controllerFrees, handlerReleases, handlerFrees,
    attributesDestroyed, children, frees;
static bool capture, hasHandler;
static void *arrays[16];
static unsigned arrayCount;
void *operator new[](std::size_t n) {
  void *p = std::malloc(n);
  if (!p)
    throw std::bad_alloc();
  if (capture) {
    assert(arrayCount < 16);
    arrays[arrayCount++] = p;
  }
  return p;
}
void operator delete[](void *p) noexcept {
  if (p && p == storage) {
    assert(handlerReleases == unsigned(hasHandler) && controllerFrees == 0);
    ++vectorFrees;
  }
  std::free(p);
}
void operator delete[](void *p, std::size_t) noexcept {
  ::operator delete[](p);
}
void operator delete(void *p) noexcept {
  if (p && p == handler)
    ++handlerFrees;
  if (p && p == controller) {
    assert(vectorFrees == 1);
    ++controllerFrees;
  }
  if (p && p == parent) {
    assert(vectorFrees == 1 && controllerFrees == 1 &&
           attributesDestroyed == 1 && children == 3);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void realAttributes(Core::Portable::Attributes *) asm(
    "__real__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *) asm(
    "__wrap__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *p) {
  if (p == attributes) {
    assert(vectorFrees == 1 && controllerFrees == 1);
    ++attributesDestroyed;
  }
  realAttributes(p);
}
struct Handler final : Core::IPropertyHandler {
  void setProperty(const Core::Property &) override { std::abort(); }
  void getProperty(Core::Property &) override { std::abort(); }
  void release() override {
    assert(vectorFrees == 0 && controllerFrees == 0);
    ++handlerReleases;
    delete this;
  }
};
struct App final : presonus::mixer_fx::AppBoundary {
  void setControllerDirty() override { std::abort(); }
  std::uint32_t getTypeNumber() override { std::abort(); }
  void updateTypeName() override { std::abort(); }
  void handleTypeChange(bool) override { std::abort(); }
};
struct Child : Core::Portable::Component {
  ~Child() override {
    assert(attributesDestroyed == 1);
    ++::children;
  }
};
extern "C" void
d0(Presonus::Mixer::FXComponent *) asm("_ZN8Presonus5Mixer11FXComponentD0Ev");
extern "C" void
d1(Presonus::Mixer::FXComponent *) asm("_ZN8Presonus5Mixer11FXComponentD1Ev");
extern "C" void
d2(Presonus::Mixer::FXComponent *) asm("_ZN8Presonus5Mixer11FXComponentD2Ev");
int main() {
  Core::Portable::ParamInfo infos[2]{};
  for (int n = 0; n < 2; ++n) {
    infos[n].type = Core::Portable::ParamInfo::kFloat;
    infos[n].tag = n;
    infos[n].maxValue = 1.f;
    std::snprintf(infos[n].name, sizeof(infos[n].name), "value%d", n);
  }
  App app;
  for (auto destroy : {d0, d1, d2})
    for (bool present : {false, true}) {
      controller = new Presonus::Dsp::SLReverbController(0);
      auto dsp = std::make_unique<Presonus::DspComponent>(
          "fx", static_cast<Presonus::Dsp::SLReverbController *>(controller),
          Presonus::dspcomponent_port::AdoptController{});
      dsp->coreComponent().addParameters(infos, 2);
      attributes = &dsp->linkAttributes();
      attributes->set("alternate", 42);
      auto *parameter = dsp->coreComponent().getParameterByTag(0);
      auto state =
          std::make_unique<presonus::mixer_fx::State>(presonus::mixer_fx::State{
              dsp->coreComponent(), *parameter,
              *dsp->coreComponent().getParameterByTag(1), app});
      auto interpolation =
          std::make_unique<presonus::mixer_fx::InterpolatorState>();
      auto *binding = interpolation.get();
      binding->parameters[0] = parameter;
      for (unsigned n = 0; n < 3; ++n)
        dsp->coreComponent().addChild(new Child);
      hasHandler = present;
      handler = present ? new Handler : nullptr;
      vectorFrees = controllerFrees = handlerReleases = handlerFrees =
          attributesDestroyed = children = frees = 0;
      storage = nullptr;
      auto *p = new Presonus::Mixer::FXComponent(
          presonus::mixer_fx::OwnedLifecycle{}, std::move(state),
          std::move(dsp), std::move(interpolation),
          static_cast<Handler *>(handler));
      parent = p;
      arrayCount = 0;
      capture = true;
      p->setInterpolator(0, 0);
      capture = false;
      storage = binding->deferred.getItems();
      bool allocated = false;
      for (unsigned i = 0; i < arrayCount; ++i)
        if (arrays[i] == storage)
          allocated = true;
      assert(allocated);

      assert(storage && binding->deferred.count() == 1 &&
             binding->deferred.at(0) == parameter);
      destroy(p);
      assert(vectorFrees == 1 && controllerFrees == 1 &&
             handlerReleases == unsigned(present) &&
             handlerFrees == unsigned(present) &&
             frees == unsigned(destroy == d0));
      if (destroy != d0)
        ::operator delete(p);
      assert(frees == 1);
      parent = controller = handler = storage = nullptr;
      attributes = nullptr;
    }
}
