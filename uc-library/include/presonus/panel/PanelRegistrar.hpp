#pragma once
#include "core/system/corethread.h"
#include "presonus/panel/RegistrarGroupConstruction.hpp"
#include "presonus/panel/protocol_comm.hpp"
#include "presonus/surface_panel/ControlHelpers.hpp"
#include "presonus/surface_panel/OutputPin.hpp"
namespace presonus::panel_binding {
// Independent borrowed port state, no original registrar layout claim.
struct RegistrarLifecycleAccess;
struct PanelRegistrarPortState {
  Presonus::IPanelPort *port = nullptr;
  bool secondaryEnabled = false;
  Presonus::IPanelPort *secondaryPort = nullptr;
  Presonus::Panel::IPanelIO *primaryIO = nullptr;
  Presonus::Panel::IPanelIO *secondaryIO = nullptr;
  // Explicit initialized source-port input for the word consumed by %d.
  // Original field name/declaration/initialization/layout remain unresolved.
  std::int32_t descriptionNumber = 0;
  int panelVersion = 0, secondaryVersion = 0;
};
} // namespace presonus::panel_binding
namespace Presonus::Panel {
// Partial source-port declaration in the original namespace. Original
// lifecycle, inheritance, return declarations and ARM layout remain unresolved.
class PanelRegistrar : public ControlRegistrar {
public:
  explicit PanelRegistrar(
      presonus::panel_binding::PanelRegistrarPortState &state)
      : state_(state), resetLock_(std::make_unique<Core::Threads::Lock>()) {}
  struct SourcePortOwnedConstruction {};
  PanelRegistrar(SourcePortOwnedConstruction,
                 presonus::panel_binding::PanelRegistrarPortState &,
                 presonus::panel_binding::RegistrarSwitchMetadata);
  ~PanelRegistrar() override;
  // Original helper names/parameters, provisional portable void returns.
  void init();
  void addSwitchControlGroup(int, bool);
  // Independent source-port getter, not an original method identity.
  std::int32_t sourcePortDescriptionNumber() const {
    return state_.descriptionNumber;
  }
  void start();
  int getPanelVersion(bool);
  int getPanelVersion();
  int queryPanelVersion(bool);
  void resetBoard(int mode, int board);
  void onProgress(const char *, float);
  void bootComplete();
  void enableAMP(bool);
  const char *getPanelPortName();
  const char *getLcdPortName();
  Presonus::IPanelPort *getPort() const override;
  void writeDualMsg(Uart_Msg_Type &) override;
  int mapGroupIdToControlType(ControlRegistrar::ControlType) const;

private:
  friend struct presonus::panel_binding::RegistrarLifecycleAccess;
  presonus::panel_binding::PanelRegistrarPortState &state_;
  // Independent owned CCL lock; no native offset/layout claim.
  bool ownsLifecycle_ = false;
  presonus::panel_binding::RegistrarSwitchMetadata switchMetadata_{};
  std::unique_ptr<OutputPin> memberPin9_, memberPin96_;
  std::unique_ptr<Core::Threads::Lock> resetLock_;
};
} // namespace Presonus::Panel
