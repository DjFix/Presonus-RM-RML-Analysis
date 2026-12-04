#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "presonus/panel/RegistrarGroupConstruction.hpp"
#include "presonus/panel/RegistrarOwnedLifecycle.hpp"
#include "presonus/panel/WolverinePanelRegistrar.hpp"
#include "presonus/panel/registrar_group_registry.hpp"
#include "presonus/panel/simulate_comm.hpp"
#include "presonus/panel/switch_control.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <memory>
#include <new>
namespace presonus::panel_binding {
struct RegistrarLifecycleAccess {
  static auto &delegates(Presonus::Panel::ControlRegistrar &r) {
    return r.ownedLifecycle_->delegates;
  }
};
} // namespace presonus::panel_binding
using namespace Presonus::Panel;
namespace {
struct Event {
  char code;
  int value;
} events[512];
int ne = 0;
struct Watch {
  void *p;
  char code;
  int value;
  bool freed;
} watches[256];
int nw = 0;
struct Allocation {
  void *p;
  size_t size;
  bool freed;
} allocs[100000];
int na = 0;
bool tracking = false;
void watch(void *p, char c, int v) {
  assert(nw < 256);
  watches[nw++] = {p, c, v, false};
}
void release(void *p) {
  for (int i = 0; i < na; ++i)
    if (allocs[i].p == p)
      allocs[i].freed = true;
  if (tracking)
    for (int i = 0; i < nw; ++i)
      if (watches[i].p == p) {
        assert(!watches[i].freed);
        watches[i].freed = true;
        assert(ne < 512);
        events[ne++] = {watches[i].code, watches[i].value};
      }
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
  release(p);
  __real__ZdlPv(p);
}
extern "C" void __real__ZdlPvm(void *, size_t);
extern "C" void __wrap__ZdlPvm(void *p, size_t n) {
  release(p);
  __real__ZdlPvm(p, n);
}
extern "C" void __real__ZdaPv(void *);
extern "C" void __wrap__ZdaPv(void *p) {
  release(p);
  __real__ZdaPv(p);
}
extern "C" void base_d2(void *) asm("_ZN8Presonus5Panel16ControlRegistrarD2Ev");
int main(int argc, char **argv) {
  assert(argc == 3);
  int variant = std::atoi(argv[1]);
  int scenario = std::atoi(argv[2]);
  assert(variant >= 0 && variant < 3 && scenario >= 0 && scenario <= 5);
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
  (void)metadata.getParamInfoListFromGroup(15);
  // Actual source providers, borrowed by controls and not owned by registrar.
  auto primary = std::make_unique<SimulateComm>(true);
  auto secondary = std::make_unique<SimulateComm>(false);
  presonus::panel_binding::RegistrarGroupRegistry borrowed;
  std::unique_ptr<ControlGroup> borrowedGroup;
  void *storage = variant == 0 ? ::operator new(sizeof(ControlRegistrar))
                               : std::malloc(sizeof(ControlRegistrar));
  assert(storage);
  ControlRegistrar *r =
      scenario == 5 ? new (storage) ControlRegistrar(borrowed)
                    : new (storage) ControlRegistrar(
                          ControlRegistrar::SourcePortOwnedConstruction{});
  r->bindPort(primary.get());
  r->init();
  ControlGroup *orphan = nullptr;
  std::unique_ptr<ControlGroup> rejected;
  ControlRegistrar::Delegate *delegate = nullptr;
  if (scenario == 5) {
    borrowedGroup = std::make_unique<ControlGroup>(15, 0);
    assert(borrowed.groups.add(borrowedGroup.get()));
    watch(borrowedGroup.get(), 'F', 0);
  } else {
    auto populate = [&]() {
      presonus::panel_binding::populateOwnedSwitchGroup(
          *r, provider, 15, true, primary.get(), secondary.get());
    };
    if (scenario == 0)
      presonus::panel_binding::populateOwnedSwitchGroup(
          *r, provider, 2, true, primary.get(), secondary.get());
    if (scenario == 1)
      populate();
    if (scenario == 2) {
      assert(presonus::panel_binding::retainOwnedControlGroup(*r, nullptr));
      populate();
      assert(presonus::panel_binding::retainOwnedControlGroup(*r, nullptr));
      populate();
    }
    if (scenario >= 3)
      for (int i = 0; i < 32; ++i)
        populate();
    if (scenario == 4) {
      int begin = na;
      populate();
      assert(r->count() == 32);
      for (int i = begin; i < na; ++i)
        if (allocs[i].size == sizeof(ControlGroup))
          orphan = static_cast<ControlGroup *>(allocs[i].p);
      assert(orphan);
      watch(orphan, 'O', 0);
      rejected = std::make_unique<ControlGroup>(15, 0);
      assert(!presonus::panel_binding::retainOwnedControlGroup(*r,
                                                               rejected.get()));
      watch(rejected.get(), 'F', 0);
    }
    int sequence = 0;
    for (int i = 0; i < r->count(); ++i)
      if (auto *g = r->at(i)) {
        ++sequence;
        assert(g->count() == 1);
        watch(g->at(0), 'C', sequence);
        watch(g, 'G', sequence);
      }
    delegate = new ControlRegistrar::Delegate;
    auto &list =
        presonus::panel_binding::RegistrarLifecycleAccess::delegates(*r);
    assert(list.add(delegate));
    watch(delegate, 'D', 0);
    watch(list.getItems(), 'V', 0);
  }
  watch(primary.get(), 'P', 1);
  watch(secondary.get(), 'P', 2);
  watch(storage, 'R', 0);
  tracking = true;
  if (variant == 0)
    delete r;
  else if (variant == 1)
    r->~ControlRegistrar();
  else
    base_d2(r);
  tracking = false;
  bool receiver = false, vector = false;
  int count = 0;
  for (int i = 0; i < ne; ++i) {
    auto e = events[i];
    assert(e.code != 'P' && e.code != 'D' && e.code != 'F' && e.code != 'O');
    if (e.code == 'G') {
      assert(!vector);
      assert(e.value == ++count);
    }
    if (e.code == 'V')
      vector = true;
    if (e.code == 'R') {
      assert(vector || scenario == 5);
      receiver = true;
    }
  }
  int expected = scenario == 0 || scenario == 5 ? 0
                 : scenario == 1                ? 1
                 : scenario == 2                ? 2
                                                : 32;
  assert(count == expected);
  assert(vector == (scenario != 5));
  assert(receiver == (variant == 0));
  std::printf("RESULT");
  for (int i = 0; i < ne; ++i)
    std::printf(" %c:%d", events[i].code, events[i].value);
  std::printf("\n");
  // Harness cleanup after the captured production trace, never native credit.
  if (variant)
    std::free(storage);
  delete delegate;
  if (orphan)
    delete orphan;
}
