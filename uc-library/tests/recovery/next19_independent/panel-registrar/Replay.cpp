#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/RegistrarOwnedLifecycle.hpp"
#include "presonus/panel/WolverinePanelRegistrar.hpp"
#include "presonus/panel/simulate_comm.hpp"
#include "presonus/panel/uart_comm.hpp"
#include <cassert>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <pthread.h>
#include <string>
#include <unordered_map>
namespace presonus::panel_binding {
struct RegistrarLifecycleAccess {
  static auto lock(Presonus::Panel::PanelRegistrar &r) {
    return r.resetLock_.get();
  }
  static auto &delegates(Presonus::Panel::PanelRegistrar &r) {
    return r.ownedLifecycle_->delegates;
  }
};
} // namespace presonus::panel_binding
using namespace Presonus::Panel;
namespace {
struct Event {
  char code;
  int value;
} events[4096];
int ne = 0;
struct Watch {
  void *p;
  char code;
  int value;
  bool freed;
} watches[2048];
int nw = 0;
struct Allocation {
  void *p;
  size_t size;
  bool freed;
} allocs[100000];
int na = 0;
bool tracking = false;
void *mainLock = nullptr;
void event(char c, int v) {
  assert(ne < 4096);
  events[ne++] = {c, v};
}
void watch(void *p, char c, int v) {
  assert(nw < 2048);
  watches[nw++] = {p, c, v, false};
}
void released(void *p) {
  for (int i = 0; i < na; ++i)
    if (allocs[i].p == p)
      allocs[i].freed = true;
  if (tracking)
    for (int i = 0; i < nw; ++i)
      if (watches[i].p == p) {
        assert(!watches[i].freed);
        watches[i].freed = true;
        event(watches[i].code, watches[i].value);
      }
}
presonus::panel_binding::PanelRegistrarPortState *state = nullptr;
UARTComm *replacement = nullptr;
struct Pins final : presonus::surface_panel_port::OutputPinIO {
  int next = 1;
  std::unordered_map<FILE *, int> pins;
  FILE *open(const char *p, const char *) override {
    int number = -1;
    std::sscanf(p, "/sys/class/gpio/gpio%d/value", &number);
    FILE *f = reinterpret_cast<FILE *>(uintptr_t(next++));
    pins[f] = number;
    return f;
  }
  int printPin(FILE *, const char *, int) override { return 0; }
  int close(FILE *f) override {
    if (tracking && (pins[f] == 9 || pins[f] == 96))
      event('I', pins[f]);
    return 0;
  }
  void formatPath(char *out, size_t n, const char *fmt, int pin) override {
    std::snprintf(out, n, fmt, pin);
  }
  size_t write(const void *, size_t, size_t n, FILE *) override { return n; }
  int buffering(FILE *, char *, int, size_t) override { return 0; }
  int put(int c, FILE *) override { return c; }
  int error() override { return 0; }
  void log(const char *) override { std::abort(); }
  void logSet(const char *, int, int) override { std::abort(); }
};
struct IO final : presonus::panel::UartServices {
  bool mutate = false;
  int closeFile(int d) override {
    if (tracking)
      event('P', d);
    if (mutate && d == 2) {
      state->port = replacement;
      state->primaryIO = replacement;
    }
    return 0;
  }
  int openFile(const char *, int) override { std::abort(); }
  int readFile(int, void *, std::uint32_t) override { std::abort(); }
  int writeFile(int, const void *, std::uint32_t) override { std::abort(); }
  int exclusive(int, unsigned long) override { std::abort(); }
  int getAttributes(int, termios &) override { std::abort(); }
  void makeRaw(termios &) override { std::abort(); }
  int setSpeed(termios &, speed_t) override { std::abort(); }
  int setAttributes(int, int, const termios &) override { std::abort(); }
  int setFlags(int, int, int) override { std::abort(); }
  void printError(const char *) override { std::abort(); }
  std::int64_t rawTicks() override { std::abort(); }
};
void uart(IPanelIO *p, IO &io, int id) {
  auto *u = static_cast<UARTComm *>(p);
  presonus::panel::UartCommAccess::services(*u, io);
  presonus::panel::UartCommAccess::descriptor(*u, id);
}
} // namespace
extern "C" void *__real__Znwm(size_t);
extern "C" void *__wrap__Znwm(size_t n) {
  void *p = __real__Znwm(n);
  assert(na < 100000);
  allocs[na++] = {p, n, false};
  return p;
}
extern "C" void __real__ZdlPv(void *);
extern "C" void __wrap__ZdlPv(void *p) {
  released(p);
  __real__ZdlPv(p);
}
extern "C" void __real__ZdlPvm(void *, size_t);
extern "C" void __wrap__ZdlPvm(void *p, size_t n) {
  released(p);
  __real__ZdlPvm(p, n);
}
extern "C" void __real__ZN4Core8Platform9PosixLockD1Ev(void *);
extern "C" void __wrap__ZN4Core8Platform9PosixLockD1Ev(void *p) {
  if (tracking && p == mainLock)
    event('L', 0);
  __real__ZN4Core8Platform9PosixLockD1Ev(p);
}
extern "C" void __wrap__ZN4Core8Platform13CurrentThread5sleepEj(unsigned ms) {
  if (tracking && ms == 100)
    event('S', 100);
}
extern "C" void __wrap__ZN4Core11DebugPrintfEPKcz(const char *fmt, ...) {
  if (tracking && std::strstr(fmt, "resetBoard section:")) {
    va_list a;
    va_start(a, fmt);
    int section = va_arg(a, int);
    int boot = va_arg(a, int);
    va_end(a);
    assert(!state->port && !state->secondaryPort && !boot);
    event('B', section);
  }
}
int main(int argc, char **argv) {
  assert(argc == 5);
  int variant = std::atoi(argv[1]);
  int mode = std::atoi(argv[2]);
  int groups = std::atoi(argv[3]);
  int mutate = std::atoi(argv[4]);
  Pins pins;
  auto *previous =
      presonus::surface_panel_port::setOutputPinConstructionIO(&pins);
  presonus::panel_binding::PanelRegistrarPortState s;
  state = &s;
  s.descriptionNumber = mode == 2 ? 1 : 0;
  s.secondaryEnabled = mode == 1;
  WolverinePanelRegistrar metadata;
  presonus::panel_binding::RegistrarSwitchMetadata provider{
      &metadata,
      [](void *p, int g) {
        return static_cast<WolverinePanelRegistrar *>(p)
            ->getParamInfoListFromGroup(g);
      },
      [](void *p, int g) {
        return static_cast<WolverinePanelRegistrar *>(p)
            ->getParamInfoListSizeFromGroup(g);
      }};
  // Warm immutable actual table source before tracking the production
  // allocation.
  (void)metadata.getParamInfoListFromGroup(15);
  void *storage = variant == 0 ? ::operator new(sizeof(PanelRegistrar))
                               : std::malloc(sizeof(PanelRegistrar));
  assert(storage);
  auto *r = new (storage) PanelRegistrar(
      PanelRegistrar::SourcePortOwnedConstruction{}, s, provider);
  r->init();
  assert(s.port && s.secondaryPort);
  assert((s.port == s.secondaryPort) == (mode != 1));
  IO io;
  auto *originalPrimary = s.port;
  auto *originalSecondary = s.secondaryPort;
  if (mode != 2) {
    uart(s.primaryIO, io, 1);
    if (mode == 1)
      uart(s.secondaryIO, io, 2);
  }
  if (mutate) {
    assert(mode == 1);
    replacement = new UARTComm;
    uart(replacement, io, 3);
    io.mutate = true;
  }
  for (int i = 0; i < groups; ++i) {
    r->addSwitchControlGroup(15, true);
    assert(r->count() == i + 1);
    auto *g = r->at(i);
    assert(g->count() == 1);
    watch(g, 'G', i);
    watch(g->at(0), 'C', i);
  }
  // Failed group insertion has original orphan ownership, deliberately
  // retained.
  ControlGroup *orphan = nullptr;
  if (groups == 32) {
    int before = na;
    r->addSwitchControlGroup(15, true);
    assert(r->count() == 32);
    for (int i = before; i < na; ++i)
      if (allocs[i].size == sizeof(ControlGroup))
        orphan = static_cast<ControlGroup *>(allocs[i].p);
    assert(orphan);
    watch(orphan, 'O', 0);
  }
  auto *delegate = new ControlRegistrar::Delegate;
  assert(presonus::panel_binding::RegistrarLifecycleAccess::delegates(*r).add(
      delegate));
  watch(delegate, 'D', 0);
  mainLock = presonus::panel_binding::RegistrarLifecycleAccess::lock(*r);
  watch(storage, 'R', 0);
  watch(originalPrimary, 'T', 1);
  if (mode == 1)
    watch(originalSecondary, 'T', 2);
  if (mutate)
    watch(replacement, 'T', 3);
  ne = 0;
  tracking = true;
  if (variant == 0)
    delete r;
  else if (variant == 1)
    r->~PanelRegistrar();
  else {
    using Dtor = void (*)(void *);
    extern void explicitD2(void *);
    explicitD2(r);
  }
  tracking = false;
  assert(!s.port && !s.secondaryPort && !s.primaryIO && !s.secondaryIO);
  assert(presonus::panel::SimulateCommAccess::instances() == 0);
  int nextGroup = 0;
  bool slept = false, locked = false, p96 = false, p9 = false;
  for (int i = 0; i < ne; ++i) {
    auto e = events[i];
    if (e.code == 'S')
      slept = true;
    if (e.code == 'L') {
      assert(slept);
      locked = true;
    }
    if (e.code == 'I' && e.value == 96) {
      assert(locked);
      p96 = true;
    }
    if (e.code == 'I' && e.value == 9) {
      assert(p96);
      p9 = true;
    }
    if (e.code == 'G') {
      assert(p9 && e.value == nextGroup++);
    }
    assert(e.code != 'D' && e.code != 'O');
  }
  assert(nextGroup == groups && slept && locked && p96 && p9);
  bool receiverFreed = false;
  for (int i = 0; i < nw; ++i)
    if (watches[i].p == storage)
      receiverFreed = watches[i].freed;
  assert(receiverFreed == (variant == 0));
  std::printf("RESULT");
  for (int i = 0; i < ne; ++i)
    std::printf(" %c:%d", events[i].code, events[i].value);
  std::printf("\n");
  // Independent harness cleanup, never part of production/native observations.
  if (variant)
    std::free(storage);
  if (mutate)
    delete static_cast<UARTComm *>(originalPrimary);
  delete delegate;
  if (orphan)
    delete orphan;
  presonus::surface_panel_port::setOutputPinConstructionIO(previous);
}
extern "C" void
registrar_d2(void *) asm("_ZN8Presonus5Panel14PanelRegistrarD2Ev");
void explicitD2(void *p) { registrar_d2(p); }
