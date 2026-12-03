#include "core/system/coredebug.h"
#include "core/system/corethread.h"
#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/RackPanelComponent.hpp"
namespace Presonus::Panel {
void RackPanelComponent::driveLEDs(bool enabled) {
  // Reload after the synchronous callback: it can replace the registrar.
  portableState().registrar->setAllLeds(enabled);
  portableState().registrar->setAllMeters(enabled);
}
void RackPanelComponent::LEDTest(bool enabled) {
  Core::DebugPrintf("\n *********  LED Control Begins ******** \n");
  driveLEDs(enabled);
  Core::DebugPrintf(" *********  LEDs are %s ********\n\n",
                    enabled ? "ON" : "OFF");
}
void RackPanelComponent::burnInTest() {
  Core::DebugPrintf("\n *********  Burn-in Test Begins ******** \n");
  Core::DebugPrintf(" *********  Power unit down to terminate!!! ******** \n");
  driveLEDs(true);
  for (;;)
    Core::Threads::CurrentThread::sleep(1000);
}
void RackPanelComponent::SpiTest() {
  Core::DebugPrintf("\n *********  SPI Test Begins ******** \n");
  Core::DebugPrintf(" *********  Verify the LEDs blink ON and OFF ********\n");
  Core::DebugPrintf(" *********  Power off unit to end the test ********\n\n");
  for (;;) {
    driveLEDs(true);
    Core::Threads::CurrentThread::sleep(1000);
    driveLEDs(false);
    Core::Threads::CurrentThread::sleep(1000);
  }
}
} // namespace Presonus::Panel
