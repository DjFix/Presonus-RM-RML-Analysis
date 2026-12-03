#include "presonus/TargetedComponent.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
static void *parent = nullptr;
static void *children[4] = {};
static int childCount = 0, destroyed = 0, childFreed = 0, parentFreed = 0;
void operator delete(void *p) noexcept {
  for (int i = 0; i != childCount; ++i)
    if (p == children[i]) {
      assert(destroyed > childFreed);
      ++childFreed;
    }
  if (p == parent) {
    assert(destroyed == childCount && childFreed == childCount);
    ++parentFreed;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child final : Core::Portable::Component {
  ~Child() override { ++destroyed; }
};
extern "C" void targetedD1(Presonus::TargetedComponent *) asm(
    "_ZN8Presonus17TargetedComponentD1Ev");
int main() {
  for (int type = 0; type != 1; ++type)
    for (int n = 0; n != 5; ++n) {
      auto *c = new Presonus::TargetedComponent("exact D1");
      parent = c;
      destroyed = childFreed = parentFreed = childCount = 0;
      for (int i = 0; i != n; ++i) {
        auto *child = new Child;
        children[childCount++] = child;
        c->addChild(child);
      }
      Core::Portable::Component borrowed;
      c->addChild(&borrowed);
      c->removeChild(&borrowed);
      targetedD1(c);
      assert(parentFreed == 0 && childFreed == n && destroyed == n);
      ::operator delete(c); // Independent cleanup after D1; not a native event.
      assert(parentFreed == 1);
      assert(borrowed.getParent() == nullptr);
      parent = nullptr;
      childCount = 0;
    }
  std::puts("5 exact TargetedComponent D1 cases; actual production child "
            "cleanup; no self free until independent explicit storage cleanup");
}
