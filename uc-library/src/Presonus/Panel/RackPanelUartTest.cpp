#include "core/system/coredebug.h"
#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/RackPanelComponent.hpp"
#include <stdexcept>
namespace Presonus::Panel {
void RackPanelComponent::uartTest() {
  Core::DebugPrintf("\n *********  UART Test Begins ******** \n");
  auto *registrar = portableState().registrar;
  if (!registrar)
    throw std::logic_error("RackPanel UART test registrar is not bound");
  const int version = registrar->queryPanelVersion(false);
  Core::DebugPrintf("The panel version returned is %d\n", version);
  Core::DebugPrintf(" *********  UART Test %s ******** \n\n",
                    version > 0 ? "PASSED" : "FAILED");
}
} // namespace Presonus::Panel
