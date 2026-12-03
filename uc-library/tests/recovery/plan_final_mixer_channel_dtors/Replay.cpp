#include "presonus/mixer/ChannelComponent.hpp"
#include <cassert>
#include <cstdlib>
static void *parent;
static Core::Portable::Attributes *attributes;
static unsigned children, frees, attributesDestroyed;
extern "C" void realAttributes(Core::Portable::Attributes *) asm(
    "__real__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *) asm(
    "__wrap__ZN4Core8Portable10AttributesD1Ev");
extern "C" void wrapAttributes(Core::Portable::Attributes *p) {
  if (p == attributes) {
    assert(children == 0);
    ++attributesDestroyed;
  }
  realAttributes(p);
}
void operator delete(void *p) noexcept {
  if (p == parent) {
    assert(children == 3 && attributesDestroyed == 1);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override {
    assert(attributesDestroyed == 1);
    ++::children;
  }
};
extern "C" void d0(Presonus::Mixer::ChannelComponent *) asm(
    "_ZN8Presonus5Mixer16ChannelComponentD0Ev");
extern "C" void d1(Presonus::Mixer::ChannelComponent *) asm(
    "_ZN8Presonus5Mixer16ChannelComponentD1Ev");
extern "C" void d2(Presonus::Mixer::ChannelComponent *) asm(
    "_ZN8Presonus5Mixer16ChannelComponentD2Ev");
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1.f;
  Core::Portable::NumericParam parameter(info);
  presonus::mixer::ChannelState state{};
  state.level = &parameter;
  state.updates.fill(42);
  for (auto destroy : {d0, d1, d2}) {
    auto *p = new Presonus::Mixer::ChannelComponent(
        Presonus::Mixer::ChannelComponent::SourcePortConstruction{}, state);
    parent = p;
    attributes = &p->sourcePortAlternateMemory();
    children = frees = attributesDestroyed = 0;
    attributes->set("gain", 42);
    attributes->set("name", "owned-alternate");
    for (unsigned n = 0; n < 3; ++n)
      p->addChild(new Child);
    destroy(p);
    assert(children == 3 && attributesDestroyed == 1 &&
           frees == unsigned(destroy == d0));
    if (destroy != d0)
      ::operator delete(p);
    assert(frees == 1);
    parent = nullptr;
    attributes = nullptr;
    for (auto update : state.updates)
      assert(update == 42);
    parameter.setValue(0.75f, true);
    assert(parameter.getValue() == 0.75f);
  }
}
