#include "presonus/dsp/Controller.hpp"
#include "presonus/mixer/AudioComponent.hpp"
#include "presonus/mixer/GateComponent.hpp"
#include <cassert>
#include <cstdlib>
static unsigned step, handlerDestroyed, controllerDestroyed,
    attributesDestroyed, children, frees;
static void *parent;
extern "C" void realAttributes(Core::Portable::Attributes *) asm(
    "__real__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *) asm(
    "__wrap__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *p) {
  assert(step == 2);
  ++attributesDestroyed;
  realAttributes(p);
  ++step;
}
struct Handler final : Core::IPropertyHandler {
  void setProperty(const Core::Property &) override { std::abort(); }
  void getProperty(Core::Property &) override { std::abort(); }
  void release() override {
    assert(step == 0);
    ++step;
    delete this;
  }
  ~Handler() { ++handlerDestroyed; }
};
struct Controller final : Presonus::Dsp::Controller {
  Controller()
      : Presonus::Dsp::Controller(presonus::dsp::ControllerSourceTag{}) {}
  float getValue(int) const override { std::abort(); }
  float setValue(int, float) override { std::abort(); }
  void release() override {
    assert(step == 1);
    ++step;
    Presonus::Dsp::Controller::release();
  }
  ~Controller() override { ++controllerDestroyed; }
};
struct Child : Core::Portable::Component {
  ~Child() override {
    assert(step == 3);
    ++::children;
  }
};
void operator delete(void *p) noexcept {
  if (p == parent) {
    assert(step == 3 && children == 3);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void audioD0(Presonus::Mixer::AudioComponent *) asm(
    "_ZN8Presonus5Mixer14AudioComponentD0Ev");
extern "C" void gateD1(Presonus::Mixer::GateComponent *) asm(
    "_ZN8Presonus5Mixer13GateComponentD1Ev");
int main() {
  for (bool gate : {false, true}) {
    auto *handler = new Handler;
    auto *controller = new Controller;
    step = handlerDestroyed = controllerDestroyed = attributesDestroyed =
        children = frees = 0;
    if (gate) {
      auto *p = new Presonus::Mixer::GateComponent(
          Presonus::Mixer::GateComponent::SourcePortAudioLifecycle{}, "gate",
          controller, handler, 7);
      parent = p;
      for (unsigned n = 0; n < 3; ++n)
        p->addChild(new Child);
      gateD1(p);
      assert(frees == 0);
      ::operator delete(p);
    } else {
      auto *p =
          new Presonus::Mixer::AudioComponent("audio", controller, handler, 7);
      parent = p;
      p->linkAttributes().set("gain", 42);
      for (unsigned n = 0; n < 3; ++n)
        p->coreComponent().addChild(new Child);
      audioD0(p);
    }
    assert(step == 3 && handlerDestroyed == 1 && controllerDestroyed == 1 &&
           attributesDestroyed == 1 && children == 3 && frees == 1);
    parent = nullptr;
  }
}
