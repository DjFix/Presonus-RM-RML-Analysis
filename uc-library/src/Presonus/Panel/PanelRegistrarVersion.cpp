#include "core/system/coredebug.h"
#include "presonus/dice/packet_services.hpp"
#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/uart_message.hpp"
#include <stdexcept>

namespace Presonus::Panel {
int PanelRegistrar::getPanelVersion(bool secondary) {
  auto &cache = secondary ? state_.secondaryVersion : state_.panelVersion;
  cache = 0;
  auto *const port = secondary ? state_.secondaryPort : state_.port;
  if (!port)
    throw std::logic_error("PanelRegistrar version port is not bound");
  Uart_Msg_Type request{{0x67, 0, 0, 0}};
  port->writeMsg(request);
  // Signed raw nanoseconds are divided before forming the native 64-bit
  // deadline. The division bounds make +1000 representable for every int64.
  const auto deadline = presonus::dice::packetClockRawTicks() / 1000000 + 1000;
  Uart_Msg_Type response{};
  for (;;) {
    const int result = port->readMsg(response);
    const unsigned type =
        unsigned(response.bytes[0]) | unsigned(response.bytes[1]) << 8;
    if (result != 0 && type == 0x47) {
      const int version =
          unsigned(response.bytes[2]) | unsigned(response.bytes[3]) << 8;
      cache = version;
      Core::DebugPrintf(secondary ? " FPR: LCD version %d 0x%X\n"
                                  : " FPR: PANEL version %d 0x%X\n",
                        version, unsigned(version));
      return cache;
    }
    if (presonus::dice::packetClockRawTicks() / 1000000 > deadline) {
      Core::DebugPrintf(" FPR: VERSION QUERY FAILED\n");
      return 0;
    }
    Core::Threads::CurrentThread::sleep(10);
  }
}
int PanelRegistrar::getPanelVersion() { return getPanelVersion(false); }
int PanelRegistrar::queryPanelVersion(bool secondary) {
  return getPanelVersion(secondary);
}
} // namespace Presonus::Panel
