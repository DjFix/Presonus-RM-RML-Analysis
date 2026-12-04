#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/simulate_comm.hpp"
#include "presonus/panel/switch_control.hpp"
#include "presonus/panel/uart_comm.hpp"
namespace Presonus::Panel {
PanelRegistrar::PanelRegistrar(
    SourcePortOwnedConstruction,
    presonus::panel_binding::PanelRegistrarPortState &state,
    presonus::panel_binding::RegistrarSwitchMetadata metadata)
    : ControlRegistrar(ControlRegistrar::SourcePortOwnedConstruction{}),
      state_(state), ownsLifecycle_(true), switchMetadata_(metadata),
      memberPin9_(std::make_unique<OutputPin>(-1)),
      memberPin96_(std::make_unique<OutputPin>(-1)),
      resetLock_(std::make_unique<Core::Threads::Lock>()) {
  if (state.port || state.secondaryPort || state.primaryIO || state.secondaryIO)
    throw std::invalid_argument(
        "owned registrar requires empty initial port state");
  memberPin9_->setup(9);
  memberPin9_->set(1);
  memberPin96_->setup(96);
  memberPin96_->set(1);
}
void PanelRegistrar::init() {
  if (!ownsLifecycle_ || state_.port || state_.secondaryPort)
    throw std::logic_error("init requires uninitialized owned registrar");
  ControlRegistrar::init();
  Core::Threads::ScopedLock lock(*resetLock_);
  if (state_.descriptionNumber != 0) {
    auto *port = new SimulateComm(true);
    state_.port = state_.secondaryPort = port;
    state_.primaryIO = state_.secondaryIO = port;
  } else {
    auto *port = new UARTComm;
    state_.port = port;
    state_.primaryIO = port;
    if (state_.secondaryEnabled) {
      auto *secondary = new UARTComm;
      state_.secondaryPort = secondary;
      state_.secondaryIO = secondary;
    } else {
      state_.secondaryPort = port;
      state_.secondaryIO = port;
    }
  }
}
PanelRegistrar::~PanelRegistrar() {
  if (!ownsLifecycle_)
    return; // Existing explicitly borrowed source-port mode.
  // Owned mode's typed IOs are actual ProtocolComm-derived objects acquired by
  // init. State must remain valid/nonconcurrent; arbitrary borrowed IO
  // injection into this owning mode is outside its contract.
  if (state_.secondaryPort != state_.port && state_.secondaryPort)
    delete static_cast<ProtocolComm *>(state_.secondaryIO);
  // Reload live primary after secondary cleanup, matching the native path.
  if (state_.port)
    delete static_cast<ProtocolComm *>(state_.primaryIO);
  state_.port = state_.secondaryPort = nullptr;
  state_.primaryIO = state_.secondaryIO = nullptr;
  resetBoard(0, 0);
  resetBoard(1, 0);
  resetBoard(2, 0);
  Core::Threads::CurrentThread::sleep(100);
  resetLock_.reset();
  memberPin96_.reset();
  memberPin9_.reset();
  // Real owning base destructor follows automatically; groups and delegates
  // remain distinct. The actual C++ deleting destructor performs deallocation.
}
void PanelRegistrar::addSwitchControlGroup(int groupId, bool immediate) {
  if (!ownsLifecycle_)
    throw std::logic_error("switch population requires owned registrar");
  presonus::panel_binding::populateOwnedSwitchGroup(
      *this, switchMetadata_, groupId, immediate, state_.primaryIO,
      state_.secondaryIO);
}
} // namespace Presonus::Panel
