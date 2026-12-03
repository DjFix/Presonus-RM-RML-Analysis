#include "SnapshotInput.hpp"
#include "fixture_next_manager.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
#include "presonus/uc/event_factory.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <sstream>
#include <stdexcept>
using namespace Presonus::UC;
namespace {
EventFactory *activeFactory = nullptr;
bool active = false;
const Event *observedInputHeader = nullptr;
std::vector<std::string> observations, wires;
std::string hex(const void *p, std::size_t n) {
  const auto *v = static_cast<const unsigned char *>(p);
  const char *digits = "0123456789abcdef";
  std::string s;
  for (std::size_t i = 0; i < n; ++i) {
    s += digits[v[i] >> 4];
    s += digits[v[i] & 15];
  }
  return s;
}
template <std::size_t N> std::string textHex(const std::array<char, N> &v) {
  std::size_t n = 0;
  while (n < N && v[n])
    ++n;
  assert(n < N);
  return hex(v.data(), n);
}
template <class T> T &value(EventItem &item) {
  auto *typed = dynamic_cast<presonus::uc::TypedEventItem<T> *>(&item);
  assert(typed);
  return typed->value;
}
template <class T> void common(std::ostream &o, T &p) {
  const auto &h = observedInputHeader ? *observedInputHeader : p.header;
  o << "\"header\":[" << h.type << ',' << h.reserved04 << ',' << h.routeA << ','
    << h.routeB << "],\"path_hex\":\"" << textHex(p.path)
    << "\",\"flag\":" << p.index;
}
std::string decode(EventItem &item) {
  std::ostringstream o;
  o << '{';
  switch (item.getData().type) {
  case 0x5056: {
    auto &p = value<ParamValueEvent>(item);
    common(o, p);
    o << ",\"value_bits\":" << p.valueBits;
    break;
  }
  case 0x5043: {
    auto &p = value<ParamColorEvent>(item);
    common(o, p);
    o << ",\"value_bits\":" << p.colorBits;
    break;
  }
  case 0x5053: {
    auto &p = value<ParamStringEvent>(item);
    common(o, p);
    o << ",\"text_hex\":\"" << textHex(p.text) << '"';
    break;
  }
  case 0x504c: {
    auto &p = value<ParamStringListEvent>(item);
    common(o, p);
    o << ",\"field_bits\":" << p.listFieldBits << ",\"text_hex\":\""
      << textHex(p.text) << '"';
    break;
  }
  case 0x5052: {
    auto &p = value<ParamRangeEvent>(item);
    common(o, p);
    o << ",\"word_bits\":[";
    for (int i = 0; i < 5; ++i) {
      if (i)
        o << ',';
      o << p.wordBits[i];
    }
    o << "],\"labels_hex\":[\"" << textHex(p.labels[0]) << "\",\""
      << textHex(p.labels[1]) << "\"]";
    break;
  }
  default:
    std::abort();
  }
  o << '}';
  return o.str();
}
struct FixtureServer : ServerImplementation {
  using ServerImplementation::ServerImplementation;
  int handleEvent(void *, const Event &) override {
    throw std::logic_error("unused server fixture slot");
  }
};
} // namespace
extern "C" void
coreReal(Core::Portable::Component *, Core::Portable::Parameter *, int) asm(
    "__real__ZN4Core8Portable9Component12paramChangedEPNS0_9ParameterEi");
extern "C" void
coreWrap(Core::Portable::Component *, Core::Portable::Parameter *, int) asm(
    "__wrap__ZN4Core8Portable9Component12paramChangedEPNS0_9ParameterEi");
extern "C" void coreWrap(Core::Portable::Component *c,
                         Core::Portable::Parameter *p, int msg) {
  if (active)
    observations.push_back(
        "{\"kind\":\"Core::Component::paramChanged\",\"msg\":" +
        std::to_string(msg) + '}');
  coreReal(c, p, msg);
}
extern "C" int sendReal(ServerImplementation *, Event &, int) asm(
    "__real__ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_"
    "5EventEi");
extern "C" int sendWrap(ServerImplementation *, Event &, int) asm(
    "__wrap__ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_"
    "5EventEi");
extern "C" int sendWrap(ServerImplementation *s, Event &e, int flags) {
  if (active) {
    assert(activeFactory);
    char bytes[4096];
    int n = activeFactory->write(bytes, sizeof(bytes), e);
    assert(n > 0);
    std::unique_ptr<EventItem> item(activeFactory->read(bytes, n));
    assert(item);
    observedInputHeader = &e;
    observations.push_back(
        "{\"kind\":\"ServerImplementation::sendToClients\",\"flags_bits\":" +
        std::to_string(static_cast<unsigned>(flags)) +
        ",\"payload\":" + decode(*item) + '}');
    observedInputHeader = nullptr;
    wires.push_back(hex(bytes, n));
  }
  return sendReal(s, e, flags);
}
int main(int argc, char **argv) {
  assert(argc >= 18);
  SnapshotInput in;
  in.kind = argv[1];
  in.msg = std::atoi(argv[2]);
  in.publicParameter = std::atoi(argv[3]);
  in.root = std::atoi(argv[4]);
  in.suppressed = std::atoi(argv[5]);
  in.clients = std::atoi(argv[6]);
  in.enabled = std::atoi(argv[7]);
  in.path = argv[8];
  in.value = std::strtoul(argv[9], nullptr, 10);
  in.min = std::strtoul(argv[10], nullptr, 10);
  in.max = std::strtoul(argv[11], nullptr, 10);
  in.defaultValue = std::strtoul(argv[12], nullptr, 10);
  in.mid = std::strtoul(argv[13], nullptr, 10);
  in.formatter = argv[14];
  in.interpolator = argv[15];
  in.text = argv[16];
  int strings = std::atoi(argv[17]);
  const bool repeat =
      argc == 19 + strings && std::string(argv[18 + strings]) == "--coalescing";
  assert(argc == 18 + strings || repeat);
  for (int i = 0; i < strings; ++i) {
    in.nullStrings.push_back(std::string(argv[18 + i]) == "#NULL#");
    in.strings.push_back(in.nullStrings.back() ? "" : argv[18 + i]);
  }
  Core::Portable::ParamInfo info{};
  auto parameter = makeSnapshot(in, info);
  EventFactory factory;
  EventDispatcher dispatcher;
  presonus::uc::NetworkManagerState state{dispatcher, factory};
  FixtureNextManager manager(state); // sendEvent is real NetworkManager source.
  std::vector<std::unique_ptr<ClientSubscription>> clients;
  for (int i = 0; i < in.clients; ++i)
    clients.push_back(std::make_unique<ClientSubscription>(100 + i));
  auto root = std::make_unique<ServerRootComponent>(
      ServerRootComponent::SourcePortOwnedImplementation{}, "",
      std::make_unique<FixtureServer>(std::move(clients)));
  root->bindSourcePortParameterSender(manager, 0x1234);
  root->sourcePortSuppressParameterNotifications(in.suppressed);
  auto standalone = makeSnapshotComponent(parameter.release());
  auto *component = standalone.get();
  if (in.root) {
    root->addChild(standalone.release());
    assert(component->getRoot() == root.get());
  }
  activeFactory = &factory;
  active = true;
  component->ServerComponent::paramChanged(component->getParameterByTag(71),
                                           in.msg);
  active = false;
  if (repeat) {
    assert(observations.size() == 2 && in.clients == 1);
    auto &storage = presonus::uc::DispatcherSourceAccess::storage(dispatcher);
    auto *before = storage.items->getFirst();
    assert(before);
    component->ServerComponent::paramChanged(component->getParameterByTag(71),
                                             in.msg);
    assert(storage.items->getFirst() == before && before->getNext() == nullptr);
  }
  auto &queue = presonus::uc::DispatcherSourceAccess::state(dispatcher);
  std::vector<std::string> queued;
  while (auto *item = queue.retrieve()) {
    queued.push_back(decode(*item));
    assert(item->sourcePortTransportFlags == 0);
    delete item;
  }
  std::cout << "{\"trace\":[";
  for (std::size_t i = 0; i < observations.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << observations[i];
  }
  std::cout << "],\"queued\":[";
  for (std::size_t i = 0; i < queued.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << queued[i];
  }
  std::cout << "],\"wire_hex\":[";
  for (std::size_t i = 0; i < wires.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << '"' << wires[i] << '"';
  }
  std::cout << "]}\n";
}
