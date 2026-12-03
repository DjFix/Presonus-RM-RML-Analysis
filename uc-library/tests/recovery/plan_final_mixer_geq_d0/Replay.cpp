#include "presonus/mixer/GEQLinkHandler.hpp"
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
extern "C" void d0(Presonus::Mixer::GEQLinkHandler *) asm(
    "_ZN8Presonus5Mixer14GEQLinkHandlerD0Ev");
int main() {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.maxValue = 1.f;
  for (bool bound : {false, true}) {
    Core::Portable::NumericParam source(info), destination(info);
    auto *p = new Presonus::Mixer::GEQLinkHandler(&destination,
                                                  bound ? &source : nullptr);
    if (bound) {
      source.setValue(0.5f, true);
      assert(destination.getValue() == 0.5f);
      // Explicit borrowing contract: detach before destruction while source
      // lives.
      source.removeObserver(p);
    }
    parent = p;
    children = frees = 0;
    for (unsigned n = 0; n < 3; ++n)
      p->addChild(new Child);
    d0(p);
    assert(children == 3 && frees == 1);
    parent = nullptr;
    source.setValue(0.75f, true);
    assert(source.getValue() == 0.75f);
  }
}
