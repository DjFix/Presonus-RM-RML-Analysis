#include "presonus/panel/PanelRegistrar.hpp"
#include "presonus/panel/uart_comm.hpp"
#include <cassert>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <unistd.h>
#include <vector>
namespace {
std::vector<std::string> trace;
presonus::panel_binding::PanelRegistrarPortState *live = nullptr;
int sleeps = 0;
bool change = false;
void event(std::string value) { trace.push_back(value); }
struct Services : presonus::panel::UartServices {
  int failure = 0, writes = 0;
  int openFile(const char *, int) override { std::abort(); }
  int closeFile(int) override { return 0; }
  int readFile(int, void *, std::uint32_t) override { std::abort(); }
  int writeFile(int, const void *buffer, std::uint32_t size) override {
    assert(buffer && size > 0 && size < 16);
    ++writes;
    return failure ? -1 : static_cast<int>(size);
  }
  int exclusive(int, unsigned long) override { std::abort(); }
  int getAttributes(int fd, termios &value) override {
    event("get " + std::to_string(fd));
    value = {};
    return failure == 1 ? -1 : 0;
  }
  void makeRaw(termios &) override { event("raw"); }
  int setSpeed(termios &, speed_t speed) override {
    event("speed " + std::to_string(speed));
    assert(speed == B230400);
    return failure == 1 ? -1 : 0;
  }
  int setAttributes(int fd, int action, const termios &value) override {
    assert(value.c_cc[VTIME] == 0 && value.c_cc[VMIN] == 0);
    assert((value.c_cflag & (CLOCAL | CREAD | CS8)) == (CLOCAL | CREAD | CS8));
    event("attrs " + std::to_string(fd) + " " + std::to_string(action));
    return failure == 1 ? -1 : 0;
  }
  int setFlags(int fd, int command, int flags) override {
    event("flags " + std::to_string(fd) + " " + std::to_string(command) + " " +
          std::to_string(flags));
    return failure == 1 ? -1 : 0;
  }
  void printError(const char *) override { std::abort(); }
  std::int64_t rawTicks() override { std::abort(); }
};
struct Port : Presonus::Panel::UARTComm {
  int id;
  explicit Port(int value) : id(value) {}
  int writeMsg(Uart_Msg_Type &msg) override {
    constexpr char hex[] = "0123456789abcdef";
    std::string text = "msg " + std::to_string(id) + " ";
    for (auto b : msg.bytes) {
      text += hex[b >> 4];
      text += hex[b & 15];
    }
    event(text);
    return ProtocolComm::writeMsg(msg);
  }
  int enableHISpeed(bool enabled) override {
    event("enable " + std::to_string(id) + " " + std::to_string(enabled));
    return UARTComm::enableHISpeed(enabled);
  }
};
} // namespace
namespace {
int debugOutput(const char *format, va_list args) {
  char text[4096];
  int result = std::vsnprintf(text, sizeof(text), format, args);
  if (std::strcmp(text, " FPR: start\n") == 0)
    event("debug FPR: start");
  if (std::strcmp(text, " FPR: start finished\n") == 0)
    event("debug FPR: start finished");
  return result;
}
} // namespace
extern "C" int __wrap_printf(const char *format, ...) {
  va_list args;
  va_start(args, format);
  int result = debugOutput(format, args);
  va_end(args);
  return result;
}
extern "C" int __wrap___printf_chk(int, const char *format, ...) {
  va_list args;
  va_start(args, format);
  int result = debugOutput(format, args);
  va_end(args);
  return result;
}
extern "C" int __wrap_usleep(useconds_t value) {
  assert(value == 150000);
  event("sleep " + std::to_string(value / 1000));
  if (change && ++sleeps == 1)
    live->secondaryEnabled = true;
  return 0;
}
extern "C" std::FILE *__wrap_fopen(const char *, const char *) { std::abort(); }
extern "C" int __wrap_open(const char *, int, ...) { std::abort(); }
extern "C" int __wrap_socket(int, int, int) { std::abort(); }
extern "C" int __wrap_ioctl(int, unsigned long, ...) { std::abort(); }
extern "C" ssize_t __wrap_read(int, void *, size_t) { std::abort(); }
extern "C" ssize_t __wrap_write(int, const void *, size_t) { std::abort(); }
extern "C" int __wrap_close(int) { std::abort(); }
int main(int argc, char **argv) {
  assert(argc == 6);
  bool secondary = std::atoi(argv[1]), primary = std::atoi(argv[2]);
  int failure = std::atoi(argv[3]), repeat = std::atoi(argv[4]);
  change = std::atoi(argv[5]);
  Services services;
  services.failure = failure;
  Port p(0), s(1);
  presonus::panel::UartCommAccess::services(p, services);
  presonus::panel::UartCommAccess::services(s, services);
  presonus::panel::UartCommAccess::descriptor(p, failure == 2 ? -1 : 101);
  presonus::panel::UartCommAccess::descriptor(s, failure == 2 ? -1 : 102);
  presonus::panel_binding::PanelRegistrarPortState state{primary ? &p : nullptr,
                                                         secondary, &s, &p, &s};
  live = &state;
  Presonus::Panel::PanelRegistrar registrar(state);
  for (int i = 0; i < repeat; ++i) {
    registrar.start();
  }
  int messages = 0;
  std::cout << "TRACE_BEGIN\n";
  for (const auto &line : trace) {
    std::cout << line << '\n';
    if (line.rfind("msg ", 0) == 0)
      ++messages;
  }
  std::cout << "TRACE_END\n";
  assert(services.writes == messages);
  // Explicit invalid portable state never invokes an unsafe downcast/provider.
  state.secondaryEnabled = false;
  state.primaryIO = nullptr;
  state.port = &p;
  bool rejected = false;
  try {
    registrar.start();
  } catch (const std::logic_error &) {
    rejected = true;
  }
  assert(rejected);
  // Mismatched typed attestations and missing secondary IO are rejected too.
  state.primaryIO = &s;
  rejected = false;
  try {
    registrar.start();
  } catch (const std::logic_error &) {
    rejected = true;
  }
  assert(rejected);
  state.primaryIO = &p;
  state.secondaryEnabled = true;
  state.secondaryIO = nullptr;
  rejected = false;
  try {
    registrar.start();
  } catch (const std::logic_error &) {
    rejected = true;
  }
  assert(rejected);
  state.secondaryIO = &p;
  rejected = false;
  try {
    registrar.start();
  } catch (const std::logic_error &) {
    rejected = true;
  }
  assert(rejected);
}
