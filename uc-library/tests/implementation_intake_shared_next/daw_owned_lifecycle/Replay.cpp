#include "presonus/DAWClientComponent.hpp"
#include "presonus/DAWTimeInfo.hpp"
#include "presonus/uc/message_attributes.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
using namespace Presonus::UC;
namespace {
struct Event {
  char kind;
  void *pointer;
};
Event events[4096];
unsigned used;
bool observe;
unsigned callbacks;
void emit(char kind, void *pointer) {
  if (observe) {
    assert(used < 4096);
    events[used++] = {kind, pointer};
  }
}
void *baseImplementation;
struct Child : Core::Portable::Component {
  Child() : Component("owned-child") {}
  ~Child() override { emit('C', this); }
};
struct Manager : INetworkManager {
  int unregisters = 0;
  unsigned sentinel = 0;
  int handleEvent(void *, const Presonus::UC::Event &) override {
    std::abort();
  }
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
    if (observe) {
      assert(p == baseImplementation);
      emit('U', p);
    }
    return 0;
  }
  int sendEvent(const Presonus::UC::Event &, int) override { std::abort(); }
  int sendMulticastEvent(const Presonus::UC::Event &) override { std::abort(); }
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
    if (observe)
      emit('I', this);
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

struct Observer : Presonus::IDAWComponentObserver {
  void destroyed(Presonus::DAWClientComponent &client) override {
    ++callbacks;
    emit('O', this);
    assert(client.sourcePortCategoryCount() >= 0);
  }
};
struct Probe : Presonus::DAWClientComponent {
  using DAWClientComponent::DAWClientComponent;
};
} // namespace
void operator delete(void *p) noexcept {
  emit('F', p);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
int main(int argc, char **argv) {
  assert(argc == 5);
  int variant = std::atoi(argv[1]), factoryPresent = std::atoi(argv[2]),
      categoryCount = std::atoi(argv[3]), observerCount = std::atoi(argv[4]);
  Presonus::DAWTimeInfo::Factory factory;
  Presonus::DAWClientComponent::setTimeInfoFactory(factoryPresent ? &factory
                                                                  : nullptr);
  Manager manager;
  auto implementation = std::make_unique<Client>(manager);
  baseImplementation = implementation.get();
  auto *client = variant == 2
                     ? static_cast<Presonus::DAWClientComponent *>(new Probe(
                           "daw", presonus::dawclient::OwnedLifecycleTag{},
                           std::move(implementation)))
                     : new Presonus::DAWClientComponent(
                           "daw", presonus::dawclient::OwnedLifecycleTag{},
                           std::move(implementation));
  auto *child = new Child;
  client->addChild(child);
  assert(bool(client->getTimeInfo()) == bool(factoryPresent));
  void *info = client->getTimeInfo();
  Observer observers[3];
  assert(observerCount <= 3);
  for (int i = 0; i < observerCount; ++i)
    assert(client->addSourcePortObserver(observers[i]));
  Presonus::UC::MessageAttributes message("AdviseCommands");
  auto *categories = message.makeQueue("categories");
  for (int i = 0; i < categoryCount; ++i) {
    auto *a = categories->appendAttributes(message.getAllocator());
    a->set("displayName", i ? "second" : "first");
    auto *commands = a->makeQueue("commands");
    for (int j = 0; j <= i; ++j) {
      auto *c = commands->appendAttributes(message.getAllocator());
      c->set("name", j ? "B" : "A");
      c->set("category", "cat");
      c->set("displayCategory", "displaycat");
      c->set("displayName", "displayname");
    }
  }
  client->receiveSourcePortCommands(message);
  assert(client->sourcePortCategoryCount() == categoryCount);
  void *owned[32];
  unsigned ownedCount = 0;
  for (int i = 0; i < categoryCount; ++i) {
    auto &cat = client->sourcePortCategory(i);
    assert(std::strcmp(cat.displayName.str(), i ? "second" : "first") == 0);
    assert(cat.commands.count() == i + 1);
    for (int j = 0; j < cat.commands.count(); ++j) {
      auto *c = cat.commands.at(j);
      assert(std::strcmp(c->name.str(), j ? "B" : "A") == 0);
      assert(std::strcmp(c->category.str(), "cat") == 0);
      assert(std::strcmp(c->displayCategory.str(), "displaycat") == 0);
      assert(std::strcmp(c->displayName.str(), "displayname") == 0);
      assert(c->reserved.str()[0] == 0 && c->sourcePortFlags == 0);
      owned[ownedCount++] = c;
    }
    owned[ownedCount++] =
        const_cast<Presonus::DAWClientComponent::CommandCategory *>(&cat);
  }
  used = callbacks = 0;
  observe = true;
  if (variant == 0)
    delete client;
  else if (variant == 1)
    client->DAWClientComponent::~DAWClientComponent();
  else
    static_cast<Probe *>(client)->~Probe();
  observe = false;
  unsigned cursor = 0;
  for (int i = 0; i < observerCount; ++i) {
    assert(events[cursor].kind == 'O' &&
           events[cursor++].pointer == &observers[i]);
  }
  assert(callbacks == unsigned(observerCount));
  unsigned parentFrees = 0, infoFrees = 0, ownedCursor = 0;
  bool infoSeen = !factoryPresent;
  for (; cursor < used; ++cursor) {
    auto e = events[cursor];
    if (e.kind == 'I' || e.kind == 'U') {
      assert(ownedCursor == ownedCount && infoSeen &&
             e.pointer == baseImplementation);
      continue;
    }
    if (e.kind == 'C') {
      assert(e.pointer == child && ownedCursor == ownedCount && infoSeen);
      continue;
    }
    assert(e.kind == 'F');
    if (e.pointer == info && info) {
      ++infoFrees;
      infoSeen = true;
    }
    if (ownedCursor < ownedCount && e.pointer == owned[ownedCursor]) {
      assert(infoSeen);
      ++ownedCursor;
    }
    if (e.pointer == client)
      ++parentFrees;
    for (int i = 0; i < observerCount; ++i)
      assert(e.pointer != &observers[i]);
  }
  assert(manager.unregisters == 1);
  unsigned baseFrees = 0;
  for (unsigned i = 0; i < used; ++i)
    if (events[i].kind == 'F' && events[i].pointer == baseImplementation)
      ++baseFrees;
  assert(baseFrees == 1);
  unsigned childFrees = 0;
  int implementationFreeIndex = -1, childDtorIndex = -1;
  for (unsigned i = 0; i < used; ++i) {
    if (events[i].kind == 'F' && events[i].pointer == baseImplementation)
      implementationFreeIndex = int(i);
    if (events[i].kind == 'C')
      childDtorIndex = int(i);
    if (events[i].kind == 'F' && events[i].pointer == child)
      ++childFrees;
  }
  assert(childFrees == 1 && implementationFreeIndex >= 0 &&
         childDtorIndex > implementationFreeIndex);
  assert(ownedCursor == ownedCount && infoFrees == unsigned(factoryPresent) &&
         parentFrees == (variant == 0 ? 1u : 0u));
  if (variant)
    ::operator delete(client);
  Presonus::DAWClientComponent::setTimeInfoFactory(nullptr);
  // Old partial constructor remains borrowed: teardown does not call observers.
  callbacks = 0;
  {
    Presonus::DAWClientComponent legacy("legacy");
    assert(legacy.addSourcePortObserver(observers[0]));
  }
  assert(callbacks == 0);
  std::printf(
      "observers=%d info=%d categories=%d commands=%d parent=%u borrowed=1\n",
      observerCount, factoryPresent, categoryCount,
      categoryCount * (categoryCount + 1) / 2, parentFrees);
}
