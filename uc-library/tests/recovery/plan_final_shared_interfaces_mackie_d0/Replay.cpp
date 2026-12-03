#include "presonus/MackieControlExtender.hpp"
#include "presonus/MackieControlUnit.hpp"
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
extern "C" void unitD0(Presonus::MackieControlUnit *) asm(
    "_ZN8Presonus17MackieControlUnitD0Ev");
extern "C" void extenderD0(Presonus::MackieControlExtender *) asm(
    "_ZN8Presonus21MackieControlExtenderD0Ev");
int main() {
  for (int type = 0; type != 2; ++type)
    for (int n = 0; n != 5; ++n) {
      Core::Portable::Component *c =
          type == 0 ? static_cast<Core::Portable::Component *>(
                          new Presonus::MackieControlUnit)
                    : static_cast<Core::Portable::Component *>(
                          new Presonus::MackieControlExtender);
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
      if (type == 0)
        unitD0(static_cast<Presonus::MackieControlUnit *>(c));
      else
        extenderD0(static_cast<Presonus::MackieControlExtender *>(c));
      assert(parentFreed == 1 && childFreed == n && destroyed == n);
      assert(borrowed.getParent() == nullptr);
      parent = nullptr;
      childCount = 0;
    }
  std::puts("10 exact parent D0 heap cases; actual production addChild "
            "ownership, child destructors/frees before exactly one actual "
            "parent free, detached borrowed child preserved");
}
