#pragma once
#include "presonus/surface_panel/ControlHelpers.hpp"
namespace presonus::panel_binding {
// Independent composition of actual derived registrar metadata methods.
// Provisional typed source-port API, not invented original virtual
// declarations.
struct RegistrarSwitchMetadata {
  void *context;
  const Core::Portable::ParamInfo *(*list)(void *, int);
  int (*count)(void *, int);
};

// Independent production ownership gateway. Success transfers the actual
// group; failure leaves the pointer owned by the caller. Null is an empty
// fixed-roster slot. Used by the original-method source-port adapter below.
bool retainOwnedControlGroup(Presonus::Panel::ControlRegistrar &,
                             Presonus::Panel::ControlGroup *);
// Shared implementation used by PanelRegistrar::addSwitchControlGroup and
// complete ControlRegistrar source-port clients. Not an original interface.
void populateOwnedSwitchGroup(Presonus::Panel::ControlRegistrar &,
                              RegistrarSwitchMetadata, int, bool,
                              Presonus::Panel::IPanelIO *,
                              Presonus::Panel::IPanelIO *);
} // namespace presonus::panel_binding
