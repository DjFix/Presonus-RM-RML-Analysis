#include "SendBoundaryFixtureBase.hpp"
#include "presonus/uc/server_implementation.hpp"
#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <stdexcept>
using namespace Presonus::UC;
namespace {
struct SendBoundaryManager : SendBoundaryFixtureBase {
  using SendBoundaryFixtureBase::SendBoundaryFixtureBase;
  std::vector<std::string> trace;
  unsigned seed = 0, calls = 0;
  int sendEvent(const Event &e, int flags) override {
    const std::uint32_t result = 0x87654321u + calls++ * 0x1234567u + seed;
    std::ostringstream s;
    s << "{\"kind\":\"send\",\"event\":[" << e.type << ',' << e.reserved04
      << ',' << e.routeA << ',' << e.routeB
      << "],\"flags_bits\":" << static_cast<unsigned>(flags)
      << ",\"result_bits\":" << result << '}';
    trace.push_back(s.str());
    return std::bit_cast<int>(result);
  }
};
struct SendFixtureServer : ServerImplementation {
  using ServerImplementation::ServerImplementation;
  int handleEvent(void *, const Event &) override {
    throw std::logic_error("unused server fixture method");
  }
};
} // namespace
int main(int argc, char **argv) {
  assert(argc == 5);
  int count = std::atoi(argv[1]);
  unsigned flags = std::strtoul(argv[2], nullptr, 10);
  unsigned identifier = std::strtoul(argv[3], nullptr, 10);
  unsigned seed = std::strtoul(argv[4], nullptr, 10);
  assert(count == 0 || count == 1 || count == 5);
  EventFactory factory;
  EventDispatcher dispatcher;
  presonus::uc::NetworkManagerState state{dispatcher, factory};
  SendBoundaryManager manager(state);
  manager.seed = seed;
  std::vector<std::unique_ptr<ClientSubscription>> children;
  for (int i = 0; i < count; ++i)
    children.push_back(std::make_unique<ClientSubscription>(
        std::bit_cast<int>(0x80000000u + i * 13u + seed)));
  SendFixtureServer server(std::move(children));
  server.bindSourcePortSender(
      manager, std::bit_cast<int>(identifier), &manager, [](void *p) {
        static_cast<SendBoundaryManager *>(p)->trace.push_back(
            "{\"kind\":\"networkActivity\"}");
      });
  Event event{0x5056, 0x98, 0x11111111u ^ seed, 0x22222222u ^ seed};
  int result = server.sendToClients(event, std::bit_cast<int>(flags));
  assert(manager.calls == static_cast<unsigned>(count));
  std::cout << "{\"trace\":[";
  for (std::size_t i = 0; i < manager.trace.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << manager.trace[i];
  }
  std::cout << "],\"final_event\":[" << event.type << ',' << event.reserved04
            << ',' << event.routeA << ',' << event.routeB
            << "],\"result_bits\":" << std::bit_cast<unsigned>(result) << "}\n";
}
