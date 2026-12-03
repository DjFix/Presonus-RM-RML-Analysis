#include "presonus/mixer/FilterGroupManager.hpp"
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
extern "C" void d1(Presonus::Mixer::FilterGroupManager *) asm(
    "_ZN8Presonus5Mixer18FilterGroupManagerD1Ev");
extern "C" void d0(Presonus::Mixer::FilterGroupManager *) asm(
    "_ZN8Presonus5Mixer18FilterGroupManagerD0Ev");
int main() {
  for (bool deleting : {false, true}) {
    auto *p = new Presonus::Mixer::FilterGroupManager("bounded");
    parent = p;
    children = frees = 0;
    for (unsigned n = 0; n < 3; ++n)
      p->addChild(new Child);
    Core::Portable::Component borrowed;
    p->addChild(&borrowed);
    p->removeChild(&borrowed);
    if (deleting)
      d0(p);
    else
      d1(p);
    assert(children == 3 && frees == unsigned(deleting));
    assert(borrowed.getParent() == nullptr);
    if (!deleting)
      ::operator delete(p);
    assert(frees == 1);
    parent = nullptr;
  }
}
