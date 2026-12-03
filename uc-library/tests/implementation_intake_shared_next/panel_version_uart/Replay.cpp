#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/RackPanelComponent.hpp"
#include "presonus/panel/uart_comm.hpp"
#include "presonus/panel/uart_message.hpp"
#include <cassert>
#include <cstdarg>
#include <cstring>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {
struct Read {
  int result, type, version;
};
std::vector<Read> reads;
std::vector<std::int64_t> times;
std::size_t ri, ti;
std::ostringstream events;
presonus::panel_binding::PanelRegistrarPortState *state;
int selected, mutateWrite, mutateRead, debugMutation, throwStage, writeResult;
bool capture;
void require(bool b) {
  if (!b)
    throw std::runtime_error("script contract");
}
void mutatePorts();
struct Port : Presonus::IPanelPort {
  int id;
  explicit Port(int value) : id(value) {}
  int readMsg(Uart_Msg_Type &msg) override {
    require(id == selected);
    if (throwStage == 2)
      throw std::runtime_error("read");
    require(ri < reads.size());
    auto v = reads[ri++];
    msg.bytes = {std::uint8_t(v.type), std::uint8_t(v.type >> 8),
                 std::uint8_t(v.version), std::uint8_t(v.version >> 8)};
    events << "R" << id << ':' << v.result << ':' << v.type << ':' << v.version
           << ';';
    if (int(ri) == mutateRead)
      mutatePorts();
    return v.result;
  }
  int writeMsg(Uart_Msg_Type &msg) override {
    require(id == selected);
    require((msg.bytes == std::array<std::uint8_t, 4>{0x67, 0, 0, 0}));
    events << "W" << id << ":67000000;";
    if (mutateWrite)
      mutatePorts();
    if (throwStage == 1)
      throw std::runtime_error("write");
    return writeResult; // Original ignores all initial write results.
  }
};
Port primary(0), secondary(1), replacement(2);
void mutatePorts() {
  state->port = &replacement;
  state->secondaryPort = &replacement;
  state->panelVersion = -91;
  state->secondaryVersion = -92;
}
struct Deps : presonus::rackpanel_port::Dependencies {
  Presonus::Panel::ControlGroup &group(int) override {
    throw std::runtime_error("unexpected group");
  }
  Core::Portable::Component &monitorParameters() override {
    throw std::runtime_error("unexpected params");
  }
  const std::vector<presonus::rackpanel_port::Channel> &
  channels() const override {
    throw std::runtime_error("unexpected channels");
  }
  int numClients() const override {
    throw std::runtime_error("unexpected clients");
  }
  void removeDelegate(Presonus::Panel::RackPanelComponent &) override {}
};
} // namespace
namespace presonus::dice {
extern "C" std::int64_t __wrap__ZN8presonus4dice19packetClockRawTicksEv() {
  if (throwStage == 3)
    throw std::runtime_error("clock");
  require(ti < times.size());
  auto v = times[ti++];
  if (capture)
    events << "T" << v << ';';
  return v;
}
} // namespace presonus::dice
extern "C" void __wrap__ZN4Core8Platform13CurrentThread5sleepEj(unsigned n) {
  require(n == 10);
  events << "S10;";
  if (throwStage == 4)
    throw std::runtime_error("sleep");
}
extern "C" void __wrap__ZN4Core11DebugPrintfEPKcz(const char *fmt, ...) {
  if (!capture)
    return;
  va_list args;
  va_start(args, fmt);
  if (std::strstr(fmt, "LCD version") || std::strstr(fmt, "PANEL version")) {
    int v = va_arg(args, int);
    unsigned h = va_arg(args, unsigned);
    events << (std::strstr(fmt, "LCD") ? "Dlcd:" : "Dpanel:") << v << ':' << h
           << ':' << state->panelVersion << ':' << state->secondaryVersion
           << ';';
    if (debugMutation != 999999)
      (selected ? state->secondaryVersion : state->panelVersion) =
          debugMutation;
    if (throwStage == 5)
      throw std::runtime_error("debug");
  } else if (std::strstr(fmt, "QUERY FAILED"))
    events << "Dfail;";
  else if (std::strstr(fmt, "Begins"))
    events << "Dbegin;";
  else if (std::strstr(fmt, "returned"))
    events << "Dreturned:" << va_arg(args, int) << ';';
  else if (std::strstr(fmt, "UART Test %s"))
    events << "Dend:" << va_arg(args, const char *) << ';';
  else
    throw std::runtime_error("unexpected debug");
  va_end(args);
}
namespace {
struct CapturedUART : presonus::panel::UartServices {
  std::string input, written;
  std::size_t at = 0;
  int writeReturn = 5, closed = 0;
  [[noreturn]] static int unexpected() {
    throw std::runtime_error("uncaptured UART operation");
  }
  int openFile(const char *, int) override { return unexpected(); }
  int closeFile(int fd) override {
    require(fd == 71);
    ++closed;
    return 0;
  }
  int readFile(int fd, void *p, std::uint32_t n) override {
    require(fd == 71 && n == 1);
    if (at == input.size())
      return 0;
    *static_cast<char *>(p) = input[at++];
    return 1;
  }
  int writeFile(int fd, const void *p, std::uint32_t n) override {
    require(fd == 71);
    written.append(static_cast<const char *>(p), n);
    return writeReturn;
  }
  int exclusive(int, unsigned long) override { return unexpected(); }
  int getAttributes(int, termios &) override { return unexpected(); }
  void makeRaw(termios &) override { unexpected(); }
  int setSpeed(termios &, speed_t) override { return unexpected(); }
  int setAttributes(int, int, const termios &) override { return unexpected(); }
  int setFlags(int, int, int) override { return unexpected(); }
  void printError(const char *) override { unexpected(); }
  std::int64_t rawTicks() override { unexpected(); }
};
void providerChecks() {
  // Real UARTComm -> ProtocolComm -> actual codec, captured services only.
  // No open/termios/ioctl or host serial call is permitted by this provider.
  for (int choice : {0, 1})
    for (int wr : {-1, 0, 2, 5, 37}) {
      CapturedUART io;
      {
        Presonus::Panel::UARTComm uart;
        presonus::panel::UartCommAccess::services(uart, io);
        presonus::panel::UartCommAccess::descriptor(uart, 71);
        presonus::panel_binding::PanelRegistrarPortState binding{&uart, false,
                                                                 &uart};
        Presonus::Panel::PanelRegistrar registrar(binding);
        Uart_Msg_Type reply{{0x47, 0, 0x23, 0x01}};
        char encoded[32];
        int n = uart_protocol_encode(&reply, encoded);
        require(n == 5);
        io.input.assign(encoded, n);
        io.writeReturn = wr;
        state = &binding;
        selected = choice;
        debugMutation = 999999;
        throwStage = 0;
        times = {0};
        ti = 0;
        capture = false;
        require(registrar.queryPanelVersion(choice) == 0x123);
        require(io.written == "0000g" && io.at == io.input.size());
        require((choice ? binding.secondaryVersion : binding.panelVersion) ==
                0x123);
        // Repeated query reuses the real codec's emptied pending buffer and
        // clears just its own cache; there is no cached-success shortcut.
        io.at = 0;
        io.written.clear();
        ti = 0;
        require(registrar.getPanelVersion(choice) == 0x123 &&
                io.written == "0000g");
      }
      require(io.closed == 1);
    }
  std::cout << "10 real UART/ProtocolComm/codec provider paths, repeated "
               "queries, 5 write returns, captured services only\n";
}
} // namespace

int main(int argc, char **) {
  if (argc > 1) {
    providerChecks();
    return 0;
  }
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream in(line);
    int entry, choice, nr, nt;
    in >> entry >> choice >> mutateWrite >> mutateRead >> debugMutation >>
        throwStage >> writeResult >> nr >> nt;
    require(bool(in));
    reads.clear();
    times.clear();
    for (int i = 0; i < nr; ++i) {
      Read v;
      in >> v.result >> v.type >> v.version;
      reads.push_back(v);
    }
    for (int i = 0; i < nt; ++i) {
      std::int64_t v;
      in >> v;
      times.push_back(v);
    }
    require(bool(in));
    ri = ti = 0;
    events.str("");
    events.clear();
    capture = true;
    presonus::panel_binding::PanelRegistrarPortState binding{&primary, false,
                                                             &secondary};
    binding.panelVersion = 111;
    binding.secondaryVersion = 222;
    state = &binding;
    selected = (entry == 1 || entry == 3) ? 0 : choice;
    Presonus::Panel::PanelRegistrar registrar(binding);
    int result = 0;
    bool threw = false;
    try {
      if (entry == 0)
        result = registrar.getPanelVersion(choice);
      else if (entry == 1)
        result = registrar.getPanelVersion();
      else if (entry == 2)
        result = registrar.queryPanelVersion(choice);
      else if (entry == 3) {
        Deps deps;
        Presonus::Panel::RackPanelComponent rack(deps);
        rack.portableState().registrar = &registrar;
        rack.uartTest();
      } else if (entry == 4) {
        binding.port = nullptr;
        result = registrar.getPanelVersion(false);
      } else
        throw std::runtime_error("entry");
    } catch (const std::runtime_error &) {
      threw = true;
    } catch (const std::logic_error &) {
      threw = true;
    }
    capture = false;
    std::cout << result << ' ' << binding.panelVersion << ' '
              << binding.secondaryVersion << ' ' << ri << ' ' << ti << ' '
              << int(threw) << ' ' << events.str() << '\n';
  }
}
