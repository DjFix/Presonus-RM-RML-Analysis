#include "presonus/panel/RegistrarOwnedLifecycle.hpp"
namespace Presonus::Panel {
ControlRegistrar::ControlRegistrar() = default;
ControlRegistrar::ControlRegistrar(
    presonus::panel_binding::RegistrarGroupRegistry &state)
    : groupRegistry_(&state) {}
ControlRegistrar::ControlRegistrar(SourcePortOwnedConstruction)
    : ownedLifecycle_(std::make_unique<
                      presonus::panel_binding::RegistrarOwnedLifecycle>()) {}
ControlRegistrar::~ControlRegistrar() {
  if (ownedLifecycle_) {
    const int initialCount = ownedLifecycle_->groups.count();
    for (int i = 0; i < initialCount; ++i)
      delete ownedLifecycle_->groups.at(i);
    // Only storage, never Delegate objects. Pinned CCL supplies destruction.
    ownedLifecycle_.reset();
  }
}
bool ControlRegistrar::hasOwnedGroups() const { return bool(ownedLifecycle_); }
bool ControlRegistrar::retainOwnedGroup(ControlGroup *group) {
  return ownedLifecycle_ && ownedLifecycle_->groups.add(group);
}
} // namespace Presonus::Panel
