#include "core/system/coredebug.h"
#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/RackPanelComponent.hpp"
#include "presonus/panel/uart_message.hpp"
#include <cassert>
#include <cstdarg>
#include <cstdio>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
namespace {
struct Interrupt {};
std::vector<std::string> trace;
int sleeps = 0, budget = 0, writes = 0;
bool replace = false;
Presonus::Panel::RackPanelComponent *panel = nullptr;
Presonus::Panel::PanelRegistrar *replacement = nullptr;
std::string hex(const unsigned char *p, std::size_t n) {
  std::ostringstream s;
  s << std::hex << std::setfill('0');
  for (std::size_t i = 0; i < n; ++i)
    s << std::setw(2) << unsigned(p[i]);
  return s.str();
}
struct Dependencies : presonus::rackpanel_port::Dependencies {
  Presonus::Panel::ControlGroup &group(int) override {
    throw std::logic_error("unused");
  }
  Core::Portable::Component &monitorParameters() override {
    throw std::logic_error("unused");
  }
  const std::vector<presonus::rackpanel_port::Channel> &
  channels() const override {
    return channels_;
  }
  int numClients() const override { return 0; }
  void removeDelegate(Presonus::Panel::RackPanelComponent &) override {}
  std::vector<presonus::rackpanel_port::Channel> channels_;
};
class MemoryPort : public Presonus::Panel::ProtocolComm {
public:
  explicit MemoryPort(char name) : name(name) {}
  char name;
  int writeMsg(Uart_Msg_Type &m) override {
    trace.push_back(std::string(1, name) + ":" +
                    hex(m.bytes.data(), m.bytes.size()));
    ++writes;
    if (replace && writes == 1)
      panel->portableState().registrar = replacement;
    return ProtocolComm::writeMsg(m);
  }
  int write(const char *p, int n) override {
    std::cout << "WIRE " << name << ":"
              << hex(reinterpret_cast<const unsigned char *>(p), n) << '\n';
    return n;
  }
  int read(char *, int) override { return 0; }
  int open(const char *) override { throw std::logic_error("offline only"); }
  void close() override {}
  int enableHISpeed(bool) override { throw std::logic_error("offline only"); }
};
} // namespace
extern "C" void wrapDebug(const char *,
                          ...) asm("__wrap__ZN4Core11DebugPrintfEPKcz");
extern "C" void wrapDebug(const char *format, ...) {
  char text[4096];
  va_list args;
  va_start(args, format);
  int n = std::vsnprintf(text, sizeof(text), format, args);
  va_end(args);
  assert(n >= 0 && n < int(sizeof(text)));
  trace.push_back("debug:" + hex(reinterpret_cast<unsigned char *>(text), n));
}
extern "C" void
wrapSleep(unsigned) asm("__wrap__ZN4Core8Platform13CurrentThread5sleepEj");
extern "C" void wrapSleep(unsigned ms) {
  assert(ms == 1000);
  if (sleeps == budget)
    throw Interrupt{};
  ++sleeps;
  trace.push_back("sleep:1000");
}
int main() {
  using namespace Presonus::Panel;
  Dependencies deps;
  MemoryPort a('a'), b('b');
  presonus::panel_binding::PanelRegistrarPortState sa{&a, false, &b},
      sb{&b, false, &b};
  PanelRegistrar ra(sa), rb(sb);
  RackPanelComponent rack(deps);
  panel = &rack;
  replacement = &rb;
  int target, enabled, rep, secondary;
  while (std::cin >> target >> enabled >> rep >> secondary >> budget) {
    assert(target >= 0 && target < 4);
    assert(enabled == 0 || enabled == 1);
    rack.portableState().registrar = &ra;
    sa.secondaryEnabled = sb.secondaryEnabled = secondary;
    replace = rep;
    writes = sleeps = 0;
    trace.clear();
    bool interrupted = false;
    try {
      switch (target) {
      case 0:
        rack.driveLEDs(enabled != 0);
        break;
      case 1:
        rack.LEDTest(enabled != 0);
        break;
      case 2:
        rack.burnInTest();
        break;
      case 3:
        rack.SpiTest();
        break;
      }
    } catch (const Interrupt &) {
      interrupted = true;
    }
    assert(interrupted == (target >= 2));
    std::cout << "TRACE";
    for (const auto &s : trace)
      std::cout << ' ' << s;
    std::cout << '\n';
  }
}
