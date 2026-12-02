#include "presonus/uc/server.hpp"
#include <cstdio>
#include <cstdlib>
#include <new>
static void *receiver, *storage, *state;
static bool active;
static void *lastAllocation;
static int sequence, storageOrder, objectOrder, stateOrder, bad;
void *operator new(std::size_t n) {
  if (auto *p = std::malloc(n)) {
    lastAllocation = p;
    return p;
  }
  throw std::bad_alloc();
}
void *operator new[](std::size_t n) { return ::operator new(n); }
static void release(void *p) {
  if (active && p) {
    ++sequence;
    if (p == storage) {
      if (storageOrder)
        ++bad;
      storageOrder = sequence;
    }
    if (p == receiver) {
      if (objectOrder)
        ++bad;
      objectOrder = sequence;
    }
    if (p == state) {
      if (stateOrder)
        ++bad;
      stateOrder = sequence;
    }
  }
  std::free(p);
}
void operator delete(void *p) noexcept { release(p); }
void operator delete[](void *p) noexcept { release(p); }
void operator delete(void *p, std::size_t) noexcept { release(p); }
void operator delete[](void *p, std::size_t) noexcept { release(p); }
extern "C" void localD0(void *) asm("_ZN8Presonus2UC11LocalServerD0Ev");
extern "C" void localD1(void *) asm("_ZN8Presonus2UC11LocalServerD1Ev");
int main() {
  using namespace Presonus::UC;
  for (bool deleting : {false, true})
    for (bool owning : {false, true})
      for (bool populated : {false, true}) {
        presonus::uc::ServerState borrowed;
        borrowed.flags = 0x12345678;
        receiver = ::operator new(sizeof(LocalServer));
        LocalServer *p =
            owning ? new (receiver) LocalServer(19, nullptr, ServerInfo{})
                   : new (receiver) LocalServer(
                         presonus::uc::ServerSourcePortTag{}, borrowed);
        state = owning ? lastAllocation : nullptr;
        if (populated)
          p->sourcePortStorage().add(71);
        storage = populated ? &p->sourcePortStorage().at(0) : nullptr;
        sequence = storageOrder = objectOrder = stateOrder = bad = 0;
        active = true;
        using Entry = void (*)(void *);
        auto **vtable = *reinterpret_cast<void ***>(p);
        Entry entry = reinterpret_cast<Entry>(vtable[deleting ? 1 : 0]);
        if (entry != (deleting ? &localD0 : &localD1))
          return 4;
        entry(p);
        active = false;
        if (bad || (populated && !storageOrder) ||
            (!populated && storageOrder) || (owning && !stateOrder) ||
            (!owning && stateOrder) || (deleting && !objectOrder) ||
            (!deleting && objectOrder) ||
            (populated && deleting && storageOrder >= objectOrder) ||
            (owning && deleting && stateOrder >= objectOrder) ||
            borrowed.flags != 0x12345678)
          return 1;
        std::printf("%d %d %d storage=%d state=%d object=%d entry=%p\n",
                    deleting, owning, populated, storageOrder, stateOrder,
                    objectOrder, reinterpret_cast<void *>(entry));
        if (!deleting)
          ::operator delete(receiver);
      }
}
