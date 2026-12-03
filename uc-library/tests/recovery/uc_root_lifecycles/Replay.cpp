#include "core/portable/coreparaminfo.h"
#include "presonus/uc/ClientRootComponent.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
#include "presonus/uc/client_implementation.hpp"
#include "presonus/uc/server_implementation.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <new>
#include <stdexcept>
#include <vector>
using namespace Presonus::UC;
namespace {
bool active = false;
void *rootPointer = nullptr, *implementation = nullptr;
void *subscriptions[8]{}, *parameters[8]{};
int resourceCount = 0, events[128]{}, eventCount = 0;
void event(int n) {
  assert(eventCount < 128);
  events[eventCount++] = n;
}
int countEvent(int n) {
  int r = 0;
  for (int i = 0; i < eventCount; ++i)
    r += events[i] == n;
  return r;
}
void release(void *p) {
  if (active) {
    if (p == rootPointer)
      event(8);
    else if (p == implementation)
      event(4);
    else
      for (int i = 0; i < resourceCount; ++i) {
        if (p == subscriptions[i])
          event(3);
        if (p == parameters[i])
          event(7);
      }
  }
  std::free(p);
}
struct Manager : INetworkManager {
  int unregisters = 0;
  unsigned sentinel = 0;
  int handleEvent(void *, const Event &) override { std::abort(); }
  int startup(unsigned char) override { std::abort(); }
  int shutdown() override { std::abort(); }
  int setPortNumber(unsigned short, unsigned short, int) override {
    std::abort();
  }
  int setLocalName(const char *) override { std::abort(); }
  int setNetworkPriority(int) override { std::abort(); }
  int registerListener(INetworkListener *) override { std::abort(); }
  int unregisterListener(INetworkListener *) override { std::abort(); }
  int registerServer(int &, IEventHandler *, const ServerInfo &, int) override {
    std::abort();
  }
  int unregisterServer(IEventHandler *) override { std::abort(); }
  int updateServer(IEventHandler *) override { std::abort(); }
  int addRemoteServer(int &, const char *, unsigned short, unsigned short, int,
                      const ServerInfo &) override {
    std::abort();
  }
  int removeRemoteServer(int) override { std::abort(); }
  int registerHandler(int &, IEventHandler *) override { std::abort(); }
  int unregisterHandler(IEventHandler *p) override {
    ++unregisters;
    if (active) {
      assert(p == implementation);
      event(2);
    }
    return 0;
  }
  int sendEvent(const Event &, int) override { std::abort(); }
  int sendMulticastEvent(const Event &) override { std::abort(); }
  int setMulticastMapping(int, int, unsigned char, unsigned char) override {
    std::abort();
  }
  int processIdle() override { std::abort(); }
  int getServerContextInfo(ServerContextInfo &, int) override { std::abort(); }
  int addExternalConnection(IConnection *&, IDataChannel *, int, unsigned char,
                            IEventHandler *) override {
    std::abort();
  }
  int updateExternalConnection(IDataChannel *, int) override { std::abort(); }
  int removeExternalConnection(IDataChannel *) override { std::abort(); }
  int rescanAll(unsigned char) override { std::abort(); }
  int resetConnection() override { std::abort(); }
  int addErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int removeErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int simulateConnectionErrors() override { std::abort(); }
  int waitForOutgoingEvents(int) override { std::abort(); }
  int suspendNetworkAdapters(unsigned char) override { std::abort(); }
  int isSendingFromExternalConnection(int) override { std::abort(); }
};
struct Client : ClientImplementation {
  explicit Client(Manager &m)
      : ClientImplementation(presonus::uc::ClientStatePortTag{}, m, 17, 29) {}
  ~Client() override {
    if (active)
      event(1);
  }
  std::uint64_t getSystemTime() const override { return 123; }
  void updateLevels(const MeterEvent &) override { std::abort(); }
  void receiveEvent(const TimeCodeEvent &) override { std::abort(); }
  void receiveEvent(const ParamEvent &) override { std::abort(); }
  void receiveEvent(const MessageEvent &) override { std::abort(); }
  void receiveEvent(const BinaryEvent &) override { std::abort(); }
  void receiveEvent(const DebugEvent &) override { std::abort(); }
  void sendAllToServer() override { std::abort(); }
};
struct ServerImpl : ServerImplementation {
  explicit ServerImpl(std::vector<std::unique_ptr<ClientSubscription>> c)
      : ServerImplementation(std::move(c)) {}
  ~ServerImpl() override {
    if (active)
      event(1);
  }
  int handleEvent(void *, const Event &) override { std::abort(); }
};
struct Child : Core::Portable::Component {
  Child() : Component("owned") {}
  ~Child() override {
    if (active)
      event(6);
  }
};

} // namespace
void *operator new(std::size_t n) {
  if (auto *p = std::malloc(n ? n : 1))
    return p;
  throw std::bad_alloc();
}
void operator delete(void *p) noexcept { release(p); }
void operator delete(void *p, std::size_t) noexcept { release(p); }
extern "C" void coreReal(Core::Portable::Component *) asm(
    "__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void coreWrap(Core::Portable::Component *) asm(
    "__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void coreWrap(Core::Portable::Component *p) {
  if (active && p == rootPointer)
    event(5);
  coreReal(p);
}
extern "C" void
clientD0(ClientRootComponent *) asm("_ZN8Presonus2UC19ClientRootComponentD0Ev");
extern "C" void
clientD1(ClientRootComponent *) asm("_ZN8Presonus2UC19ClientRootComponentD1Ev");
extern "C" void
clientD2(ClientRootComponent *) asm("_ZN8Presonus2UC19ClientRootComponentD2Ev");
extern "C" void
serverD0(ServerRootComponent *) asm("_ZN8Presonus2UC19ServerRootComponentD0Ev");
extern "C" void
serverD1(ServerRootComponent *) asm("_ZN8Presonus2UC19ServerRootComponentD1Ev");
extern "C" void
serverD2(ServerRootComponent *) asm("_ZN8Presonus2UC19ServerRootComponentD2Ev");
void bindBorrowedCodecs(ClientRootComponent &, ClientImplementation &);
int main(int argc, char **argv) {
  assert(argc >= 2);
  if (std::strcmp(argv[1], "borrowed_root") == 0) {
    Manager m;
    {
      Client borrowed(m);
      {
        ClientRootComponent root("borrowed");
        bindBorrowedCodecs(root, borrowed);
        assert(root.sourcePortParameterClient() == &borrowed);
      }
      assert(m.unregisters == 0 && borrowed.getSystemTime() == 123);
    }
    assert(m.unregisters == 1);
    std::puts("borrowed injected client outlives root and is independently "
              "destroyed");
    return 0;
  }
  bool isClient = std::strcmp(argv[1], "client") == 0;
  assert(isClient || std::strcmp(argv[1], "server") == 0);
  assert(argc == 5);
  int variant = std::atoi(argv[2]);
  resourceCount = std::atoi(argv[3]);
  unsigned seed = std::atoi(argv[4]);
  assert(variant >= 0 && variant <= 2 && resourceCount <= 5);
  Manager manager;
  manager.sentinel = seed;
  Core::Portable::Component *root = nullptr;
  if (isClient) {
    auto impl = std::make_unique<Client>(manager);
    implementation = impl.get();
    root = new ClientRootComponent(
        ClientRootComponent::SourcePortOwnedImplementation{}, "root",
        std::move(impl));
  } else {
    std::vector<std::unique_ptr<ClientSubscription>> list;
    for (int i = 0; i < resourceCount; ++i) {
      auto p = std::make_unique<ClientSubscription>(i);
      assert(p->sourcePortInitialState());
      subscriptions[i] = p.get();
      list.push_back(std::move(p));
    }
    auto impl = std::make_unique<ServerImpl>(std::move(list));
    implementation = impl.get();
    root = new ServerRootComponent(
        ServerRootComponent::SourcePortOwnedImplementation{}, "root",
        std::move(impl));
  }
  rootPointer = root;
  std::array<Core::Portable::ParamInfo, 8> infos{};
  for (int i = 0; i < resourceCount; ++i) {
    root->addChild(new Child);
    auto &p = infos[i];
    p.tag = 100 + i;
    p.type = Core::Portable::ParamInfo::kFloat;
    p.maxValue = 255;
    p.defaultValue = seed;
    std::snprintf(p.name, sizeof(p.name), "p%d", i);
    root->addParameters(&p, 1);
    parameters[i] = root->getParameterByTag(100 + i);
    assert(parameters[i]);
  }
  eventCount = 0;
  active = true;
  if (isClient) {
    auto *p = static_cast<ClientRootComponent *>(root);
    if (variant == 0)
      clientD0(p);
    else if (variant == 1)
      clientD1(p);
    else
      clientD2(p);
  } else {
    auto *p = static_cast<ServerRootComponent *>(root);
    if (variant == 0)
      serverD0(p);
    else if (variant == 1)
      serverD1(p);
    else
      serverD2(p);
  }
  active = false;
  assert(countEvent(1) == 1 && countEvent(4) == 1 && countEvent(5) == 1 &&
         countEvent(6) == resourceCount && countEvent(7) == resourceCount &&
         countEvent(8) == (variant == 0));
  assert(countEvent(2) == (isClient ? 1 : 0) &&
         countEvent(3) == (isClient ? 0 : resourceCount));
  assert(manager.sentinel == seed && manager.unregisters == (isClient ? 1 : 0));
  assert(events[0] == 1);
  int primary = -1, provider = -1;
  for (int i = 0; i < eventCount; ++i) {
    if (events[i] == 4)
      provider = i;
    if (events[i] == 5)
      primary = i;
  }
  assert(provider >= 0 && primary > provider);
  for (int i = 0; i < eventCount; ++i) {
    if (events[i] == 3)
      assert(i < provider);
    if (events[i] == 6 || events[i] == 7)
      assert(i > primary);
  }
  if (variant == 0)
    assert(events[eventCount - 1] == 8);
  else
    ::operator delete(root);
  std::printf("{\"client\":%d,\"variant\":%d,\"resources\":%d,\"seed\":%u,"
              "\"unregister\":%d,\"subscription_free\":%d,\"provider_free\":%d,"
              "\"primary_core\":%d,\"children\":%d,\"parameters\":%d,"
              "\"receiver_free\":%d,\"events\":[",
              int(isClient), variant, resourceCount, seed, countEvent(2),
              countEvent(3), countEvent(4), countEvent(5), countEvent(6),
              countEvent(7), countEvent(8));
  for (int i = 0; i < eventCount; ++i)
    std::printf("%s%d", i ? "," : "", events[i]);
  std::puts("]}");
}
