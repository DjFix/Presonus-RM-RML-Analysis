#include "core/public/corememstream.h"
#include "presonus/MixerSceneLoader.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
static void *parent = nullptr, *child = nullptr;
static unsigned childDestroyed = 0, childFreed = 0, parentFreed = 0;
void operator delete(void *p) noexcept {
  if (p == child) {
    assert(childDestroyed == 1);
    ++childFreed;
  }
  if (p == parent) {
    assert(childFreed == (child ? 1U : 0U));
    ++parentFreed;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Stream final : Core::IO::MemoryStream {
  ~Stream() override { ++childDestroyed; }
};
extern "C" void sceneD0(MixerSceneLoader *) asm("_ZN16MixerSceneLoaderD0Ev");
int main() {
  for (int nonnull = 0; nonnull != 2; ++nonnull) {
    auto *stream = nonnull ? new Stream : nullptr;
    auto *loader =
        new MixerSceneLoader(static_cast<Core::IO::Stream *>(stream));
    parent = loader;
    child = stream;
    childDestroyed = childFreed = parentFreed = 0;
    sceneD0(loader);
    assert(childDestroyed == static_cast<unsigned>(nonnull));
    assert(childFreed == static_cast<unsigned>(nonnull) && parentFreed == 1);
    parent = child = nullptr;
  }
  std::puts("2 exact MixerSceneLoader D0 cases; production inherited stream "
            "ownership, real stream destructor/free before exactly one actual "
            "parent free");
}
