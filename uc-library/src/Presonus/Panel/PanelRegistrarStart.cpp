#include "core/system/coredebug.h"
#include "presonus/panel/PanelRegistrar.hpp"

namespace Presonus::Panel {
void PanelRegistrar::start() {
  Core::DebugPrintf(" FPR: start\n");
  Uart_Msg_Type message{{0x67, 4, 0, 0}};
  writeDualMsg(message);
  setAllLeds(false);
  setAllMeters(false);
  message = Uart_Msg_Type{{0x67, 2, 1, 0}};
  writeDualMsg(message);
  Core::Threads::CurrentThread::sleep(150);
  // Read live state after the first sleep, as in the native instructions.
  // Original secondary is mandatory when enabled; reject incomplete portable
  // setup explicitly instead of invoking an invalid native pointer.
  if (state_.secondaryEnabled) {
    if (!state_.secondaryIO || state_.secondaryIO != state_.secondaryPort)
      throw std::logic_error(
          "PanelRegistrar secondary IO is not bound to its port");
    state_.secondaryIO->enableHISpeed(true);
  }
  if (auto *port = getPort()) {
    if (!state_.primaryIO || state_.primaryIO != port)
      throw std::logic_error(
          "PanelRegistrar primary IO is not bound to its port");
    state_.primaryIO->enableHISpeed(true);
  }
  Core::Threads::CurrentThread::sleep(150);
  scanSurface();
  message = Uart_Msg_Type{{0x67, 9, 0, 0}};
  writeDualMsg(message);
  Core::DebugPrintf(" FPR: start finished\n");
}
} // namespace Presonus::Panel
