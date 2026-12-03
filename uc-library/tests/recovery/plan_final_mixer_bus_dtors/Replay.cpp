#include "presonus/mixer/FXBusComponent.hpp"
#include "presonus/mixer/MonoBusComponent.hpp"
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
extern "C" void fxD0(Presonus::Mixer::FXBusComponent *) asm(
    "_ZN8Presonus5Mixer14FXBusComponentD0Ev");
extern "C" void fxD1(Presonus::Mixer::FXBusComponent *) asm(
    "_ZN8Presonus5Mixer14FXBusComponentD1Ev");
extern "C" void monoD0(Presonus::Mixer::MonoBusComponent *) asm(
    "_ZN8Presonus5Mixer16MonoBusComponentD0Ev");
extern "C" void monoD1(Presonus::Mixer::MonoBusComponent *) asm(
    "_ZN8Presonus5Mixer16MonoBusComponentD1Ev");
int main() {
  presonus::mixer::ChannelState state{};
  state.updates.fill(42);
  presonus::output_port::Bindings outputState{state};
  Presonus::Mixer::OutputComponent output(outputState);
  presonus::send_output_port::SendState sendState{outputState};
  sendState.sendChanged = 17;
  std::vector<presonus::send_output_port::SendState *> borrowedChildren{
      &sendState};
  for (bool fx : {false, true})
    for (bool deleting : {false, true}) {
      Presonus::Mixer::ChannelComponent *p =
          fx ? static_cast<Presonus::Mixer::ChannelComponent *>(
                   new Presonus::Mixer::FXBusComponent(output, sendState,
                                                       borrowedChildren))
             : static_cast<Presonus::Mixer::ChannelComponent
                               *>(new Presonus::Mixer::MonoBusComponent(
                   Presonus::Mixer::ChannelComponent::SourcePortConstruction{},
                   state));
      parent = p;
      attributes = &p->sourcePortAlternateMemory();
      children = frees = attributesDestroyed = 0;
      attributes->set("alternate", 42);
      for (unsigned n = 0; n < 3; ++n)
        p->addChild(new Child);
      if (fx) {
        if (deleting)
          fxD0(static_cast<Presonus::Mixer::FXBusComponent *>(p));
        else
          fxD1(static_cast<Presonus::Mixer::FXBusComponent *>(p));
      } else {
        if (deleting)
          monoD0(static_cast<Presonus::Mixer::MonoBusComponent *>(p));
        else
          monoD1(static_cast<Presonus::Mixer::MonoBusComponent *>(p));
      }
      assert(children == 3 && attributesDestroyed == 1 &&
             frees == unsigned(deleting));
      if (!deleting)
        ::operator delete(p);
      assert(frees == 1);
      parent = nullptr;
      attributes = nullptr;
      assert(sendState.sendChanged == 17 && borrowedChildren.size() == 1 &&
             borrowedChildren[0] == &sendState);
      for (auto update : state.updates)
        assert(update == 42);
    }
}
