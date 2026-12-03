#include "presonus/panel/pan_meter_control.hpp"
#include <array>
#include <cstddef>
#include <iostream>
#include <new>
#include <string_view>
using Presonus::Panel::PanMeterControl;
extern "C" void constructC1(void *,
                            int) asm("_ZN8Presonus5Panel15PanMeterControlC1Ei");
extern "C" void constructC2(void *,
                            int) asm("_ZN8Presonus5Panel15PanMeterControlC2Ei");
static void observe(PanMeterControl &p) {
  using C = presonus::panel::ControlAccess;
  using M = presonus::surface_panel_port::MeterControlAccess;
  using L = presonus::panel::MeterLevelControlAccess;
  std::cout << C::tag(p) << ' ' << C::lastLevel(p) << ' '
            << (p.getParameter() != nullptr) << ' '
            << (p.getAltParameter() != nullptr) << ' '
            << (p.getTertiaryParameter() != nullptr) << ' '
            << (C::io(p) != nullptr) << ' ' << M::direction(p) << ' '
            << (M::overrideCount(p) != nullptr) << ' ' << L::parameterMode(p)
            << ' ' << L::clipActive(p) << ' ' << L::transmittedMode(p) << ' '
            << L::blank(p) << ' ' << L::offset(p) << ' '
            << (L::customTable(p) != nullptr) << ' '
            << (p.castTo(0x50616e43) == &p) << '\n';
}
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  const std::string_view mode(argv[1]);
  int tag;
  while (std::cin >> tag) {
    const int timersBefore = presonus::panel::ControlAccess::timers().count();
    {
      alignas(PanMeterControl) std::array<std::byte, sizeof(PanMeterControl)>
          raw;
      raw.fill(std::byte{0xa7});
      if (mode == "c1")
        constructC1(raw.data(), tag);
      else if (mode == "c2")
        constructC2(raw.data(), tag);
      else
        return 3;
      auto *p = std::launder(reinterpret_cast<PanMeterControl *>(raw.data()));
      observe(*p);
      // Actual complete destructor, no synthetic cleanup event or receiver
      // delete.
      p->~PanMeterControl();
    }
    if (presonus::panel::ControlAccess::timers().count() != timersBefore)
      return 4;
    struct Derived : PanMeterControl {
      explicit Derived(int t) : PanMeterControl(t) {}
    };
    {
      Derived derived(tag);
      if (derived.castTo(0x50616e43) != &derived)
        return 5;
    }
    if (presonus::panel::ControlAccess::timers().count() != timersBefore)
      return 6;
  }
  return std::cin.eof() ? 0 : 7;
}
