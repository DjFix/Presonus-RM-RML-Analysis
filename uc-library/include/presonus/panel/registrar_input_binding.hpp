#pragma once
#include "presonus/surface_panel/ControlHelpers.hpp"
namespace presonus::panel_binding {
// Independent application boundary gateways, no original virtual layout claim.
struct RegistrarInputState {
  void *context = nullptr;
  int (*mapGroup)(void *, int) = nullptr;
  Presonus::Panel::ControlRegistrar::Delegate **delegates = nullptr;
  std::uint32_t delegateCount = 0;
  void (*encoderChanged)(Presonus::Panel::ControlRegistrar::Delegate *,
                         const Presonus::Panel::ControlRegistrar &, int, int,
                         Presonus::Panel::EncoderControl *) = nullptr;
  void (*potChanged)(Presonus::Panel::ControlRegistrar::Delegate *,
                     const Presonus::Panel::ControlRegistrar &, int, int,
                     Presonus::Panel::PotControl *) = nullptr;
  void (*faderStatusChanged)(Presonus::Panel::ControlRegistrar::Delegate *,
                             const Presonus::Panel::ControlRegistrar &, int,
                             unsigned char,
                             Presonus::Panel::FaderControl *) = nullptr;
};
} // namespace presonus::panel_binding
