#include "presonus/MeterManager.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
#include <stdexcept>
using namespace Presonus::UC;
namespace {
struct Trace {
  char kind;
  void *p;
};
Trace trace[512];
unsigned used;
bool observe;
void *lastArray;
void emit(char kind, void *p) {
  if (observe) {
    assert(used < 512);
    trace[used++] = {kind, p};
  }
}
struct Manager : INetworkManager {
  int unregisters = 0;
  unsigned sentinel = 0;
  int handleEvent(void *, const Presonus::UC::Event &) override {
    std::abort();
  }
  int startup(unsigned char) override { std::abort(); }
  int shutdown() override { std::abort(); }
  int setPortNumber(unsigned short, unsigned short, int) override {
    std::abort();
  }
  int setLocalName(const char *) override { std::abort(); }
  int setNetworkPriority(int) override { std::abort(); }
  int registerListener(INetworkListener *) override { std::abort(); }
  int unregisterListener(INetworkListener *) override { std::abort(); }
  int registerServer(int &, IEventHandler *, const ServerInfo &, int) override {
    std::abort();
  }
  int unregisterServer(IEventHandler *) override { std::abort(); }
  int updateServer(IEventHandler *) override { std::abort(); }
  int addRemoteServer(int &, const char *, unsigned short, unsigned short, int,
                      const ServerInfo &) override {
    std::abort();
  }
  int removeRemoteServer(int) override { std::abort(); }
  int registerHandler(int &, IEventHandler *) override { std::abort(); }
  int unregisterHandler(IEventHandler *p) override {
    ++unregisters;
    if (observe) {
      assert(p == nullptr);
      emit('U', p);
    }
    return 0;
  }
  int sendEvent(const Presonus::UC::Event &, int) override { std::abort(); }
  int sendMulticastEvent(const Presonus::UC::Event &) override { std::abort(); }
  int setMulticastMapping(int, int, unsigned char, unsigned char) override {
    std::abort();
  }
  int processIdle() override { std::abort(); }
  int getServerContextInfo(ServerContextInfo &, int) override { std::abort(); }
  int addExternalConnection(IConnection *&, IDataChannel *, int, unsigned char,
                            IEventHandler *) override {
    std::abort();
  }
  int updateExternalConnection(IDataChannel *, int) override { std::abort(); }
  int removeExternalConnection(IDataChannel *) override { std::abort(); }
  int rescanAll(unsigned char) override { std::abort(); }
  int resetConnection() override { std::abort(); }
  int addErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int removeErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int simulateConnectionErrors() override { std::abort(); }
  int waitForOutgoingEvents(int) override { std::abort(); }
  int suspendNetworkAdapters(unsigned char) override { std::abort(); }
  int isSendingFromExternalConnection(int) override { std::abort(); }
};

struct Probe : Presonus::MeterManagerBase {
  using MeterManagerBase::MeterManagerBase;
};
} // namespace
void *operator new[](std::size_t n) {
  void *p = std::malloc(n ? n : 1);
  if (!p)
    throw std::bad_alloc();
  lastArray = p;
  return p;
}
void operator delete[](void *p) noexcept {
  emit('F', p);
  std::free(p);
}
void operator delete[](void *p, std::size_t) noexcept {
  ::operator delete[](p);
}
extern "C" void lockReal(void *) asm("__real__ZN4Core8Platform9PosixLockD1Ev");
extern "C" void lockWrap(void *) asm("__wrap__ZN4Core8Platform9PosixLockD1Ev");
extern "C" void lockWrap(void *p) {
  emit('L', p);
  lockReal(p);
}
extern "C" void
threadReal(void *) asm("__real__ZN4Core8Platform11PosixThreadD2Ev");
extern "C" void
threadWrap(void *) asm("__wrap__ZN4Core8Platform11PosixThreadD2Ev");
extern "C" void threadWrap(void *p) {
  emit('T', p);
  threadReal(p);
}
extern "C" void
maidBaseReal(void *) asm("__real__ZN8Presonus15MeterBallisticsD2Ev");
extern "C" void
maidBaseWrap(void *) asm("__wrap__ZN8Presonus15MeterBallisticsD2Ev");
extern "C" void maidBaseWrap(void *p) {
  emit('D', p);
  maidBaseReal(p);
}
void operator delete(void *p) noexcept {
  emit('F', p);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
int main(int argc, char **argv) {
  assert(argc == 3);
  int variant = std::atoi(argv[1]), n = std::atoi(argv[2]);
  Manager network;
  Presonus::MeterManagerBase *base;
  if (variant == 2)
    base = new Presonus::MeterManager(presonus::meter::OwnedRostersTag{},
                                      nullptr, network);
  else
    base = new Presonus::MeterManagerBase(presonus::meter::OwnedRostersTag{},
                                          nullptr, network);
  Presonus::MeterMaid *primary[3], *sections[3], *secondary[3];
  auto get = [&](int i, int selector, int kind) {
    if (variant == 2)
      return static_cast<Presonus::MeterManager *>(base)->getMeterMaid(
          i, selector, kind);
    return base->getSourcePortMeterMaid(i, selector, kind);
  };
  void *arrays[3]{};
  for (int i = 0; i < n; ++i) {
    lastArray = nullptr;
    primary[i] = get(i, 0, 0);
    if (lastArray)
      arrays[0] = lastArray;
    lastArray = nullptr;
    sections[i] = get(i, 4, 0);
    if (lastArray)
      arrays[1] = lastArray;
    assert(primary[i] && sections[i] && primary[i] != sections[i]);
    assert(get(i, 0, 0) == primary[i]);
    assert(get(i, 4, 0) == sections[i]);
    if (variant == 2) {
      lastArray = nullptr;
      secondary[i] = get(i, 0, 1);
      if (lastArray)
        arrays[2] = lastArray;
      assert(secondary[i] && secondary[i] != primary[i] &&
             secondary[i] != sections[i]);
    }
  }
  if (variant != 2) {
    bool rejected = false;
    try {
      (void)base->getSourcePortMeterMaid(0, 0, 1);
    } catch (const std::invalid_argument &) {
      rejected = true;
    }
    assert(rejected);
  }
  used = 0;
  observe = true;
  if (variant == 0)
    delete base;
  else if (variant == 1)
    base->MeterManagerBase::~MeterManagerBase();
  else
    static_cast<Presonus::MeterManager *>(base)->MeterManager::~MeterManager();
  observe = false;
  unsigned expected = 0, parent = 0;
  unsigned logical = 0, lockCount = 0, threadCount = 0;
  void *destroyedMaid = nullptr;
  const unsigned totalLogical =
      unsigned(n * (variant == 2 ? 3 : 2) + (n ? (variant == 2 ? 3 : 2) : 0));
  for (unsigned i = 0; i < used; ++i) {
    if (trace[i].kind == 'D') {
      assert(!destroyedMaid);
      destroyedMaid = trace[i].p;
      continue;
    }
    if (trace[i].kind == 'L') {
      assert(logical == totalLogical && threadCount == 0);
      ++lockCount;
      continue;
    }
    if (trace[i].kind == 'T') {
      assert(logical == totalLogical && lockCount == 1);
      ++threadCount;
      continue;
    }
    if (trace[i].kind != 'F')
      continue;
    void *p = trace[i].p;
    if (p == base) {
      assert(threadCount == 1);
      ++parent;
    }
    for (int group = 0; group < 3; ++group)
      if (arrays[group] && p == arrays[group]) {
        const unsigned order =
            group == 2 ? 0u : unsigned(group + (variant == 2 ? 1 : 0));
        assert(logical == order * unsigned(n + 1) + unsigned(n));
        ++logical;
      }
    for (int j = 0; j < n; ++j) {
      if (p == primary[j]) {
        assert(expected == unsigned((variant == 2 ? n : 0) + j));
        assert(destroyedMaid == p);
        destroyedMaid = nullptr;
        ++expected;
        ++logical;
      }
      if (p == sections[j]) {
        assert(expected == unsigned((variant == 2 ? n : 0) + n + j));
        assert(destroyedMaid == p);
        destroyedMaid = nullptr;
        ++expected;
        ++logical;
      }
      if (variant == 2 && p == secondary[j]) {
        assert(expected == unsigned(j));
        assert(destroyedMaid == p);
        destroyedMaid = nullptr;
        ++expected;
        ++logical;
      }
    }
  }
  assert(expected == unsigned(n * (variant == 2 ? 3 : 2)) &&
         parent == unsigned(variant == 0));
  assert(network.unregisters == 0 && lockCount == 1 && threadCount == 1 &&
         logical == totalLogical && destroyedMaid == nullptr);
  if (variant)
    ::operator delete(base);
  // Caller-owned legacy roster survives borrowed Manager destruction.
  presonus::meter::ManagerRosters borrowed;
  Presonus::MeterMaid *alive;
  {
    Presonus::MeterManager view(presonus::meter::ManagerSourcePortTag{},
                                nullptr, network, borrowed);
    alive = view.getMeterMaid(0, 0, 0);
    assert(alive);
  }
  assert(borrowed.primary.count() == 1 && borrowed.primary.at(0) == alive);
  (void)alive->isClipped();
  std::printf(
      "variant=%d primary=%d sections=%d secondary=%d parent=%u borrowed=1\n",
      variant, n, n, variant == 2 ? n : 0, parent);
}
