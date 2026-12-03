#include "presonus/mixer/GlobalComponent.hpp"
#include <cassert>
#include <cstdlib>
static void *parent;
static unsigned children, frees;
void operator delete(void *p) noexcept {
  if (p == parent) {
    assert(children == 3);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override { ++::children; }
};
extern "C" void d2(Presonus::Mixer::GlobalComponent *) asm(
    "_ZN8Presonus5Mixer15GlobalComponentD2Ev");
extern "C" void d0(Presonus::Mixer::GlobalComponent *) asm(
    "_ZN8Presonus5Mixer15GlobalComponentD0Ev");
int main() {
  Presonus::Mixer::MixerComponentBase mixer;
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1.f;
  Core::Portable::NumericParam source(info), destination(info);
  for (bool deleting : {false, true}) {
    auto *p = new Presonus::Mixer::GlobalComponent(mixer);
    p->bindHighDefParameters(&source, &destination);
    assert(p->countParameters() == 53);
    parent = p;
    children = frees = 0;
    for (unsigned n = 0; n < 3; ++n)
      p->addChild(new Child);
    if (deleting)
      d0(p);
    else
      d2(p);
    assert(children == 3 && frees == unsigned(deleting));
    if (!deleting)
      ::operator delete(p);
    assert(frees == 1);
    parent = nullptr;
    source.setValue(0.75f, true);
    assert(source.getValue() == 0.75f);
    destination.setValue(0.25f, true);
    assert(destination.getValue() == 0.25f);
  }
}
