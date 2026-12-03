#include "presonus/panel/GPIOControlGroup.hpp"
#include "presonus/panel/control.hpp"
#include "presonus/surface_panel/ControlGroup.hpp"
#include "presonus/surface_panel/ControlHelpers.hpp"
#include <array>
#include <cassert>
#include <cstddef>
#include <iostream>
#include <string>

namespace {
std::array<void *, 257> destroyed{};
std::array<bool, 257> freed{};
unsigned destructors;
unsigned deallocations;
bool observe;
bool lifecycleObservation = false;
void *lifecycleReceiver = nullptr;
std::array<void *, 258> freeOrder{};
unsigned freeEvents = 0;

void send(void *, Uart_Msg_Type &) {}
void mode(void *, bool) {}
void touch(void *, Touchscreen_Type &) {}
void recordFree(void *p) {
  if (!observe)
    return;
  if (lifecycleObservation && p == lifecycleReceiver) {
    assert(freeEvents < freeOrder.size());
    freeOrder[freeEvents++] = p;
  }

  for (unsigned i = 0; i < destructors; ++i)
    if (destroyed[i] == p && !freed[i]) {
      freed[i] = true;
      ++deallocations;
      if (lifecycleObservation) {
        assert(freeEvents < freeOrder.size());
        freeOrder[freeEvents++] = p;
      }

      return;
    }
}
} // namespace
extern "C" void realControlD2(Presonus::Panel::Control *) asm(
    "__real__ZN8Presonus5Panel7ControlD2Ev");
extern "C" void wrapControlD2(Presonus::Panel::Control *) asm(
    "__wrap__ZN8Presonus5Panel7ControlD2Ev");
extern "C" void wrapControlD2(Presonus::Panel::Control *p) {
  if (observe) {
    assert(destructors < destroyed.size());
    // Every constructed control is destroyed exactly once.
    for (unsigned i = 0; i < destructors; ++i)
      assert(destroyed[i] != p);
    destroyed[destructors++] = p;
  }
  realControlD2(p);
}
extern "C" void realDelete(void *) asm("__real__ZdlPv");
extern "C" void wrapDelete(void *) asm("__wrap__ZdlPv");
extern "C" void wrapDelete(void *p) {
  recordFree(p);
  realDelete(p);
}
extern "C" void realSizedDelete(void *, std::size_t) asm("__real__ZdlPvm");
extern "C" void wrapSizedDelete(void *, std::size_t) asm("__wrap__ZdlPvm");
extern "C" void wrapSizedDelete(void *p, std::size_t n) {
  recordFree(p);
  realSizedDelete(p, n);
}
extern "C" void groupBaseD2(Presonus::Panel::ControlGroup *) asm(
    "_ZN8Presonus5Panel12ControlGroupD2Ev");
namespace {
struct LifecycleControl final : Presonus::Panel::Control {
  explicit LifecycleControl(int tag) : Control(tag) {}
  ~LifecycleControl() override = default;
};
int lifecycle(int argc, char **argv) {
  assert(argc == 4);
  const std::string kind = argv[1], variant = argv[2], roster = argv[3];
  assert(kind == "base" || kind == "gpio");
  assert(variant == "D0" || variant == "D1" || variant == "D2");
  assert(kind != "gpio" || variant != "D2");
  Presonus::Panel::ControlGroup *group =
      kind == "gpio" ? static_cast<Presonus::Panel::ControlGroup *>(
                           new Presonus::Panel::GPIOControlGroup(42, 0))
                     : new Presonus::Panel::ControlGroup(42, 0);
  std::array<void *, 3> children{};
  for (char id : roster) {
    if (id == '-')
      continue;
    assert(id >= '0' && id <= '2');
    Presonus::Panel::Control *child =
        id == '0' ? nullptr : new LifecycleControl(id - '0');
    if (child)
      children[id - '0'] = child;
    int before = group->count();
    group->add(child);
    assert(group->count() == before + 1);
  }
  destroyed.fill(nullptr);
  freed.fill(false);
  destructors = deallocations = freeEvents = 0;
  lifecycleReceiver = group;
  lifecycleObservation = observe = true;
  if (variant == "D0")
    delete group;
  else if (kind == "gpio")
    static_cast<Presonus::Panel::GPIOControlGroup *>(group)
        ->Presonus::Panel::GPIOControlGroup::~GPIOControlGroup();
  else if (variant == "D1")
    group->Presonus::Panel::ControlGroup::~ControlGroup();
  else
    groupBaseD2(group);
  observe = lifecycleObservation = false;
  auto label = [&](void *p) {
    if (p == lifecycleReceiver)
      return std::string("group");
    for (unsigned i = 1; i < children.size(); ++i)
      if (p == children[i])
        return std::to_string(i);
    assert(false);
    return std::string();
  };
  if (!destructors)
    std::cout << '-';
  for (unsigned i = 0; i < destructors; ++i)
    std::cout << (i ? "," : "") << label(destroyed[i]);
  std::cout << ' ';
  if (!freeEvents)
    std::cout << '-';
  for (unsigned i = 0; i < freeEvents; ++i)
    std::cout << (i ? "," : "") << label(freeOrder[i]);
  std::cout << ' ' << (variant == "D0" ? 0 : 1) << '\n';
  if (variant != "D0")
    ::operator delete(group);
  lifecycleReceiver = nullptr;
  return 0;
}
} // namespace
int main(int argc, char **argv) {
  if (argc != 1)
    return lifecycle(argc, argv);

  for (unsigned count : {0u, 1u, 3u, 257u}) {
    destroyed.fill(nullptr);
    freed.fill(false);
    destructors = deallocations = 0;
    Core::Portable::ParamList parameters;
    presonus::surface::PanelRegistrarCommandState command{};
    presonus::surface::RegistrarTestState state(
        {nullptr, send, mode, touch, nullptr});
    Presonus::Surface::PanelRegistrar registrar(parameters, command);
    registrar.bindTests(state);
    std::array<Core::Portable::ParamInfo, 257> info{};
    for (unsigned i = 0; i < info.size(); ++i)
      info[i].tag = static_cast<int>(i);
    observe = true;
    // Actual production insertion, not test-only ownership injection.
    registrar.addSwitchControlGroup(42, info.data(), static_cast<int>(count));
    assert(state.groups.size() == 1);
    assert(state.groups[0]->count() ==
           static_cast<int>(count > 256 ? 256 : count));
    assert(state.switches
               .empty()); // No second owner for successfully inserted controls.
    const unsigned rejected = count > 256 ? count - 256 : 0;
    // Capacity rejection is destroyed/freed by the caller's retained
    // unique_ptr.
    assert(destructors == rejected && deallocations == rejected);
    state.groups.clear(); // Real production ControlGroup destructor ->
                          // Switch/LED/Control -> allocator.
    assert(destructors == count && deallocations == count);
    observe = false;
  }
}
