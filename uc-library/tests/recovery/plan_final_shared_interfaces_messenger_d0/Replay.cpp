#include "presonus/link/Messenger.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <pthread.h>
struct SlotAccess : Core::Portable::Singleton<Presonus::Link::Messenger> {
  static void set(Presonus::Link::Messenger *p) { theInstance = p; }
  static Presonus::Link::Messenger *get() { return theInstance; }
};
static void *watched = nullptr;
static unsigned frees = 0, lockDestroys = 0;
extern "C" int __real_pthread_mutex_destroy(pthread_mutex_t *);
extern "C" int __wrap_pthread_mutex_destroy(pthread_mutex_t *p) {
  ++lockDestroys;
  return __real_pthread_mutex_destroy(p);
}
void operator delete(void *p) noexcept {
  if (p == watched) {
    assert(lockDestroys == 1);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void
messengerD0(Presonus::Link::Messenger *) asm("_ZN8Presonus4Link9MessengerD0Ev");
int main() {
  for (int mode = 0; mode != 3; ++mode) {
    auto *target = new Presonus::Link::Messenger;
    auto *foreign = mode == 2 ? new Presonus::Link::Messenger : nullptr;
    SlotAccess::set(mode == 0 ? nullptr : mode == 1 ? target : foreign);
    watched = target;
    frees = lockDestroys = 0;
    messengerD0(target);
    assert(frees == 1 && lockDestroys == 1);
    assert(SlotAccess::get() == (mode == 2 ? foreign : nullptr));
    watched = nullptr;
    SlotAccess::set(nullptr);
    delete foreign;
  }
  std::puts("3 exact Messenger D0 cases; actual real mutex destruction before "
            "exactly one actual receiver free; actual provider singleton slot "
            "null/matching/foreign cleanup");
}
