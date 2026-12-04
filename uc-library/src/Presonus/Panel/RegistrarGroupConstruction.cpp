#include "presonus/panel/RegistrarGroupConstruction.hpp"
#include "presonus/panel/switch_control.hpp"
namespace presonus::panel_binding {
bool retainOwnedControlGroup(Presonus::Panel::ControlRegistrar &registrar,
                             Presonus::Panel::ControlGroup *group) {
  return registrar.retainOwnedGroup(group);
}
void populateOwnedSwitchGroup(Presonus::Panel::ControlRegistrar &registrar,
                              RegistrarSwitchMetadata metadata, int groupId,
                              bool immediate,
                              Presonus::Panel::IPanelIO *primary,
                              Presonus::Panel::IPanelIO *secondary) {
  if (!metadata.list || !metadata.count)
    throw std::logic_error("owned registrar requires actual metadata provider");
  const auto *info = metadata.list(metadata.context, groupId);
  if (!info)
    return;
  const int count = metadata.count(metadata.context, groupId);
  auto group = std::make_unique<Presonus::Panel::ControlGroup>(groupId, count);
  for (int i = 0; i < count; ++i) {
    auto control = std::make_unique<Presonus::Panel::SwitchControl>(
        info[i].tag, groupId, immediate);
    control->setIO((info[i].flags & 0x40) ? secondary : primary);
    auto *raw = control.release();
    group->add(raw);
  }
  group->sort();
  // Original full32 behavior: allocated group becomes an unowned orphan.
  // No invented cleanup. General gateway callers may retain failure ownership.
  auto *raw = group.release();
  (void)retainOwnedControlGroup(registrar, raw);
}
} // namespace presonus::panel_binding
