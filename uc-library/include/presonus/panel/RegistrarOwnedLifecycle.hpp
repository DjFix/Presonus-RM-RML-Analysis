#pragma once
#include "presonus/surface_panel/ControlHelpers.hpp"
namespace presonus::panel_binding {
// Two independent native ownership domains. Fixed groups are owned objects;
// delegate pointers are borrowed and their official CCL vector owns storage.
// Storage is portable, not the original ARM32 layout.
struct RegistrarOwnedLifecycle {
  Core::FixedSizeVector<Presonus::Panel::ControlGroup *, 32> groups;
  Core::Vector<Presonus::Panel::ControlRegistrar::Delegate *> delegates;
};
} // namespace presonus::panel_binding
