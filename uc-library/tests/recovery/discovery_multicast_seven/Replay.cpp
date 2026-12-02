#include "presonus/uc/MulticastDatagramProvider.hpp"
#include "presonus/uc/basic_connection_runtime.hpp"
#include "presonus/uc/discovery_events.hpp"
#include "presonus/uc/discovery_ownership.hpp"
#include "presonus/uc/server.hpp"
#include "presonus/uc/source_default_factory.hpp"
#include <cerrno>
#include <cstdarg>
#include <cstdlib>
#include <cstring>
#include <ifaddrs.h>
#include <iostream>
#include <netinet/in.h>
#include <stdexcept>
#include <sys/socket.h>
#include <vector>
using namespace Presonus::UC;
struct Reply final : IDiscoveryReplyHandler {
  void *seen = nullptr;
  void onRegistrationCompleted(void *) override {
    throw std::logic_error("unexpected callback");
  }
  void onServerRemoved(void *) override {
    throw std::logic_error("unexpected callback");
  }
  void onServerChanged(void *, const char *) override {
    throw std::logic_error("unexpected callback");
  }
  void onServerAdded(void *identity, const DiscoveryDescriptor &d) override {
    if (seen)
      throw std::logic_error("duplicate callback");
    seen = identity;
    std::cout << d.info.flags << '|' << d.word9 << '|' << d.addresses[0];
    for (auto *s : d.info.strings)
      std::cout << '|' << s;
    std::cout << '|' << d.addresses[1];
  }
};
struct Handler final : UDPDiscoveryHandler {
  using UDPDiscoveryHandler::UDPDiscoveryHandler;
  bool registerServer(void *&, const DiscoveryDescriptor &, int) override {
    throw std::logic_error("unexpected call");
  }
  void processDiscovery() override {
    throw std::logic_error("unexpected call");
  }
  void onMulticastEvent(const char *, unsigned short, unsigned short, int,
                        EventItem *) override {
    throw std::logic_error("unexpected call");
  }
};
namespace {
std::vector<unsigned char> sentFrame, receiveFrame;
int nextDescriptor = 100, sendMode = 0, readCalls = 0, sendCalls = 0;
int destroyedItems = 0;
unsigned lastDestinationPort = 0;
int joinsCaptured = 0, closesCaptured = 0, bindsCaptured = 0, writesChecked = 0;
bool writeReady = true, forceSocketError = false;
void *trackedConnection = nullptr, *trackedReceiverBacking = nullptr;
char lifecycleTrace[8]{};
int lifecycleTraceSize = 0;
bool lifecycleActive = false;
std::int64_t nowMilliseconds = 10000;
} // namespace
extern "C" int __wrap_socket(int family, int type, int protocol) {
  if (family != AF_INET || type != SOCK_DGRAM || protocol != IPPROTO_UDP)
    std::abort();
  return nextDescriptor++;
}
extern "C" int __wrap_close(int fd) {
  ++closesCaptured;
  if (fd < 100 || fd >= nextDescriptor)
    std::abort();
  return 0;
}
extern "C" int __wrap_setsockopt(int fd, int level, int option, const void *,
                                 socklen_t) {
  if (level == IPPROTO_IP && option == IP_ADD_MEMBERSHIP)
    ++joinsCaptured;
  if (fd < 100 || fd >= nextDescriptor)
    std::abort();
  return 0;
}
extern "C" int __wrap_getsockopt(int fd, int level, int option, void *value,
                                 socklen_t *size) {
  if (fd < 100 || fd >= nextDescriptor || level != SOL_SOCKET ||
      option != SO_ERROR || *size != sizeof(int))
    std::abort();
  *static_cast<int *>(value) = forceSocketError ? 1 : 0;
  return 0;
}
extern "C" int __wrap_bind(int fd, const sockaddr *, socklen_t) {
  ++bindsCaptured;
  if (fd < 100 || fd >= nextDescriptor)
    std::abort();
  return 0;
}
extern "C" int __wrap_getsockname(int fd, sockaddr *address, socklen_t *size) {
  if (fd < 100 || fd >= nextDescriptor || *size < sizeof(sockaddr_in))
    std::abort();
  sockaddr_in local{};
  local.sin_family = AF_INET;
  local.sin_port = htons(4444);
  local.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  std::memcpy(address, &local, sizeof(local));
  *size = sizeof(local);
  return 0;
}
extern "C" int __wrap_fcntl(int fd, int, ...) {
  if (fd < 100 || fd >= nextDescriptor)
    std::abort();
  return 0;
}
extern "C" ssize_t __wrap_sendto(int fd, const void *bytes, size_t size, int,
                                 const sockaddr *address, socklen_t length) {
  if (fd < 100 || fd >= nextDescriptor || length < sizeof(sockaddr_in) ||
      address->sa_family != AF_INET)
    std::abort();
  lastDestinationPort =
      ntohs(reinterpret_cast<const sockaddr_in *>(address)->sin_port);
  const auto *begin = static_cast<const unsigned char *>(bytes);
  sentFrame.assign(begin, begin + size);
  ++sendCalls;
  if (sendMode == 1)
    return size - 1;
  if (sendMode == 2) {
    errno = EAGAIN;
    return -1;
  }
  return size;
}
extern "C" ssize_t __wrap_recvfrom(int fd, void *bytes, size_t size, int,
                                   sockaddr *address, socklen_t *length) {
  if (fd < 100 || fd >= nextDescriptor || *length < sizeof(sockaddr_in))
    std::abort();
  ++readCalls;
  if (receiveFrame.empty()) {
    errno = EAGAIN;
    return -1;
  }
  if (size < receiveFrame.size())
    std::abort();
  auto count = receiveFrame.size();
  std::memcpy(bytes, receiveFrame.data(), count);
  receiveFrame.clear();
  sockaddr_in remote{};
  remote.sin_family = AF_INET;
  remote.sin_port = htons(3333);
  remote.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  std::memcpy(address, &remote, sizeof(remote));
  *length = sizeof(remote);
  return count;
}
extern "C" int __wrap_select(int, fd_set *read, fd_set *write, fd_set *error,
                             timeval *) {
  if (write) {
    ++writesChecked;
    if (!writeReady) {
      FD_ZERO(write);
      return 0;
    }
  }
  if (error) {
    FD_ZERO(error);
    return 0;
  }
  if (read && receiveFrame.empty()) {
    FD_ZERO(read);
    return 0;
  }
  return 1;
}
extern "C" int __wrap_clock_gettime(clockid_t, timespec *time) {
  time->tv_sec = nowMilliseconds / 1000;
  time->tv_nsec = nowMilliseconds % 1000 * 1000000;
  return 0;
}
extern "C" int __wrap_getifaddrs(ifaddrs **) { std::abort(); }
extern "C" int __wrap_gethostname(char *, size_t) { std::abort(); }
extern "C" int __wrap_pthread_create(pthread_t *, const pthread_attr_t *,
                                     void *(*)(void *), void *) {
  std::abort();
}
extern "C" void __real__ZN8Presonus2UC9EventItemD2Ev(void *);
extern "C" void __wrap__ZN8Presonus2UC9EventItemD2Ev(void *item) {
  ++destroyedItems;
  if (lifecycleActive)
    lifecycleTrace[lifecycleTraceSize++] = 'Q';
  __real__ZN8Presonus2UC9EventItemD2Ev(item);
}
struct Sink final : IMulticastReceiver,
                    presonus::uc::MulticastReceiveDisposition {
  bool handled = false;
  bool throwBeforeHandling = false;
  int calls = 0;
  std::unique_ptr<EventItem> retained;
  void onMulticastEvent(const char *, unsigned short, unsigned short, int,
                        EventItem *) override {
    std::abort();
  }
  bool receive(const char *host, unsigned short first, unsigned short second,
               int locality, EventItem &item) override {
    if (std::string(host) != "127.0.0.1" || first != 4444 || second != 3333 ||
        locality != 0 || item.getData().type != 17473)
      std::abort();
    ++calls;
    if (throwBeforeHandling)
      throw std::logic_error("captured receiver throw");
    if (handled)
      retained.reset(&item);
    return handled;
  }
};
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __real__ZdaPv(void *);
extern "C" void __wrap__ZdlPv(void *p) {
  if (lifecycleActive && p == trackedConnection)
    lifecycleTrace[lifecycleTraceSize++] = 'D';
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  if (lifecycleActive && p == trackedConnection)
    lifecycleTrace[lifecycleTraceSize++] = 'D';
  __real__ZdlPvm(p, n);
}
extern "C" void __wrap__ZdaPv(void *p) {
  if (lifecycleActive && p == trackedReceiverBacking)
    lifecycleTrace[lifecycleTraceSize++] = 'R';
  __real__ZdaPv(p);
}
extern "C" void callMulticastC2(MulticastConnection *) asm(
    "_ZN8Presonus2UC19MulticastConnectionC2Ev");
extern "C" void callMulticastD2(MulticastConnection *) asm(
    "_ZN8Presonus2UC19MulticastConnectionD2Ev");
struct QueuedItem final : EventItem {
  Event header{0x1234, 16, 0, 0};
  Event &getData() override { return header; }
};
int lifecycleProbe(const std::string &requestedVariant) {
  const bool populated = requestedVariant.rfind("empty", 0) != 0;
  const std::string variant =
      populated ? requestedVariant : requestedVariant.substr(5);
  using namespace presonus::uc;
  EventFactory factory;
  BasicConnectionTypedValues values;
  BasicConnectionProviderScope scope(factory, values);
  void *raw = ::operator new(sizeof(MulticastConnection));
  auto *connection = static_cast<MulticastConnection *>(raw);
  if (variant == "C2")
    callMulticastC2(connection);
  else
    new (raw) MulticastConnection;
  MulticastDatagramProvider provider(*connection);
  const auto &state = provider.sourceState();
  if (BasicConnectionSourceAccess::connectionType(*connection) != 0 ||
      state.group.getIPv4() != 0xef200402 || state.group.port != 0 ||
      state.broadcast.getIPv4() != 0xffffffff ||
      state.broadcast.port != 47809 || state.resetMarker != 1 ||
      state.groupPending != 0 || state.receivers.count() != 0 ||
      state.unicastStorage.count != 0 || state.multicastStorage.count != 0)
    return 30;
  Sink receiver;
  if (populated) {
    connection->addReceiver(&receiver);
    trackedReceiverBacking = state.receivers.getItems();
    if (!trackedReceiverBacking || state.receivers.count() != 1 ||
        state.unicastStorage.count != 1 || state.multicastStorage.count != 1)
      return 31;
    if (!connection->queueEvent(new QueuedItem) ||
        !connection->hasQueuedEvents())
      return 32;
    connection->cleanup();
  }
  trackedConnection = connection;
  lifecycleActive = true;
  if (variant == "D1") {
    connection->~MulticastConnection();
  } else if (variant == "D2") {
    callMulticastD2(connection);
  } else
    delete connection;
  lifecycleActive = false;
  const std::string observed(lifecycleTrace, lifecycleTraceSize);
  const bool nondeleting = variant == "D1" || variant == "D2";
  if (observed !=
      (populated ? (nondeleting ? "RQ" : "RQD") : (nondeleting ? "" : "D"))) {
    std::cerr << "lifecycle=" << observed << "\n";
    return 33;
  }
  if (nondeleting)
    ::operator delete(raw);
  trackedReceiverBacking = nullptr;
  trackedConnection = nullptr;
  std::cout << requestedVariant
            << " initialized239.32.4.2 port0 broadcast47809 marker1; actual "
               "receiver/queue/allocation teardown="
            << observed << "\n";
  return 0;
}
struct DiscoveryReply final : IDiscoveryReplyHandler {
  int registered = 0, added = 0, removed = 0, changed = 0;
  std::vector<std::string> trace;
  void onRegistrationCompleted(void *) override {
    ++registered;
    trace.push_back("registered");
  }
  void onServerAdded(void *, const DiscoveryDescriptor &) override {
    ++added;
    trace.push_back("added");
  }
  void onServerRemoved(void *) override {
    ++removed;
    trace.push_back("removed");
  }
  void onServerChanged(void *, const char *) override {
    ++changed;
    trace.push_back("changed");
  }
};
int defaultQueueProcessProbe() {
  using namespace presonus::uc;
  EventFactory factory;
  BasicConnectionTypedValues values;
  BasicConnectionProviderScope scope(factory, values);
  MulticastConnection connection;
  auto *item = new QueuedItem;
  item->header.type = 20047;
  if (!connection.queueEvent(item) || !connection.hasQueuedEvents())
    return 55;
  const int before = destroyedItems;
  connection.process(true);
  if (connection.hasQueuedEvents() || sendCalls != 2 ||
      destroyedItems - before != 2)
    return 56;
  connection.cleanup();
  std::cout << "default public enqueue/query/process: queued=true, actual "
               "sends=2, deleted=2, queued=false\n";
  return 0;
}
int borrowedQueueQueryProbe() {
  using namespace presonus::uc;
  EventFactory factory;
  CclAdapterServices services;
  AdapterHandlerState adapterState(services);
  AdapterHandler adapter(AdapterSourcePortTag{}, adapterState);
  OwnedEventQueueState owned(
      nullptr,
      [](void *, const Event &, QueueValueKind) -> void * { std::abort(); });
  EventQueue queue(owned);
  BasicConnectionState basic{
      &queue, &factory, &owned.view, &owned, [](void *p, EventItem *item) {
        static_cast<OwnedEventQueueState *>(p)->append(item);
      }};
  MulticastConnectionState state(basic, adapter, adapterState);
  MulticastConnection connection(MulticastSourcePortTag{}, state);
  auto *item = new QueuedItem;
  connection.queueEvent(item);
  const bool publicQueued = connection.hasQueuedEvents(),
             actualQueued = !queue.isEmpty();
  std::cout << "public=" << publicQueued << " actual=" << actualQueued << "\n";
  return publicQueued == actualQueued ? 0 : 54;
}
int processProbe(const std::string &scenario) {
  using namespace presonus::uc;
  using namespace Core::Sockets;
  EventFactory factory;
  CclAdapterServices services;
  AdapterHandlerState adapterState(services);
  adapterState.cacheValid = 1;
  adapterState.storage.count = 1;
  adapterState.storage.values[0].setIP(127, 0, 0, 1);
  adapterState.changed = scenario == "changed";
  AdapterHandler adapter(AdapterSourcePortTag{}, adapterState);
  OwnedEventQueueState ownedQueue(
      nullptr,
      [](void *, const Event &, QueueValueKind) -> void * { std::abort(); });
  EventQueue outgoing(ownedQueue);
  BasicConnectionState queue{&outgoing, &factory, &ownedQueue.view, &ownedQueue,
                             [](void *p, EventItem *item) {
                               static_cast<OwnedEventQueueState *>(p)->append(
                                   item);
                             }};
  MulticastConnectionState state(queue, adapter, adapterState);
  state.boundPort = 4444;
  state.broadcast.setIP(255, 255, 255, 255, 47809);
  state.group.setIP(239, 32, 4, 2);
  const bool enabled = scenario != "empty";
  state.unicastEnabled = enabled;
  state.multicastEnabled = enabled;
  state.resetMarker = scenario == "marker";
  state.groupPending = scenario == "retry";
  if (enabled) {
    state.unicastStorage.sockets[0] = new Socket(kInternet, kDatagram, kUDP);
    state.unicastStorage.count = 1;
    state.multicastStorage.sockets[0] = new Socket(kInternet, kDatagram, kUDP);
    state.multicastStorage.count = 1;
  }
  MulticastConnection connection(MulticastSourcePortTag{}, state);
  if (scenario == "send" || scenario == "sendFail") {
    auto *item = new QueuedItem;
    item->header.type = 20047;
    connection.queueEvent(item);
    if (scenario == "sendFail") {
      item = new QueuedItem;
      item->header.type = 20047;
      connection.queueEvent(item);
      writeReady = false;
    }
  }
  if (scenario == "read" || scenario == "outgoingOnly") {
    char bytes[256]{};
    Event noop{20047, 16, 0, 0};
    int size = factory.write(bytes, sizeof(bytes), noop);
    if (size <= 0)
      return 41;
    receiveFrame = {'U', 'C', 0, 1, 0x5c, 0x11};
    receiveFrame.insert(receiveFrame.end(), bytes, bytes + size);
  }
  forceSocketError = scenario == "errors";
  nowMilliseconds = 10000;
  const int before = destroyedItems;
  const bool outgoingOnly = scenario == "marker" || scenario == "send" ||
                            scenario == "sendFail" ||
                            scenario == "outgoingOnly";
  connection.process(outgoingOnly);
  int remaining = 0;
  for (auto *item = ownedQueue.items->getFirst(); item; item = item->getNext())
    ++remaining;
  std::cout << "\n@PROCESS|" << unsigned(state.resetMarker) << '|' << remaining
            << '|' << destroyedItems - before - readCalls << '|' << readCalls
            << '|' << writesChecked << '|' << joinsCaptured << '|'
            << closesCaptured << '|' << bindsCaptured << '|'
            << unsigned(state.groupPending) << '\n';
  forceSocketError = false;
  connection.cleanup();
  return 0;
}
int controlProbe(const std::string &method, const std::string &scenario) {
  using namespace presonus::uc;
  using namespace Core::Sockets;
  EventFactory factory;
  CclAdapterServices services;
  AdapterHandlerState adapterState(services);
  adapterState.cacheValid = 1;
  adapterState.storage.count = 1;
  adapterState.storage.values[0].setIP(127, 0, 0, 1);
  AdapterHandler adapter(AdapterSourcePortTag{}, adapterState);
  OwnedEventQueueState ownedQueue(
      nullptr,
      [](void *, const Event &, QueueValueKind) -> void * { std::abort(); });
  EventQueue outgoing(ownedQueue);
  BasicConnectionState queue{&outgoing, &factory, &ownedQueue.view, &ownedQueue,
                             [](void *p, EventItem *item) {
                               static_cast<OwnedEventQueueState *>(p)->append(
                                   item);
                             }};
  MulticastConnectionState state(queue, adapter, adapterState);
  state.boundPort = 4444;
  state.unicastEnabled = 1;
  state.unicastStorage.sockets[0] = new Socket(kInternet, kDatagram, kUDP);
  state.unicastStorage.count = 1;
  MulticastConnection connection(MulticastSourcePortTag{}, state);
  DiscoveryEntryOwnership ownership;
  DiscoveryHandlerState discoveryState;
  discoveryState.ownership = &ownership;
  discoveryState.connection = &connection;
  DiscoveryReply reply;
  discoveryState.reply = &reply;
  UDPDiscoveryHandler handler(DiscoverySourcePortTag{}, discoveryState);
  UDPDiscoveryEntry *entry = nullptr;
  if (method != "register" && scenario != "new") {
    entry = ownership.create();
    discoveryState.entries.add(entry);
    auto &value = ownership.stateFor(entry);
    value.host = "127.0.0.1";
    value.port = 2222;
    value.replyPort = 3333;
    value.identifier = 7;
    value.versionWord = 3;
    value.attributes.words[0] = 3;
    value.displayName = "old";
    value.attributes.strings[3] = "old";
  }
  nowMilliseconds = scenario == "early" ? 2499 : 10000;
  if (method == "register") {
    DiscoveryDescriptor description;
    description.word9 = 19;
    description.info.flags = 3;
    description.info.strings = {
        "kind", "vendor", "{04030201-0605-0807-090A-0B0C0D0E0F10}", "model"};
    description.addresses[1] = "display";
    void *identity = nullptr;
    handler.registerServer(identity, description, scenario.back() - '0');
    entry = static_cast<UDPDiscoveryEntry *>(identity);
  } else if (method == "multicast") {
    discoveryState.browsing = 1;
    TypedEventItem<DiscoveryAliveEvent> item;
    item.value.header = {17473, 292, 7, 19};
    item.value.versionBits = 0x80010003;
    const unsigned char uid[16] = {1, 2,  3,  4,  5,  6,  7,  8,
                                   9, 10, 11, 12, 13, 14, 15, 16};
    std::memcpy(&item.value.extensionBits, uid, 16);
    for (int i = 0; i < 4; ++i) {
      std::string text = "field" + std::to_string(i);
      std::memcpy(item.value.strings[i].data(), text.c_str(), text.size() + 1);
    }
    if (scenario == "leave")
      item.value.header.type = 17484;
    if (scenario == "query" || scenario == "queryRename") {
      item.value.header.type = 17489;
      auto &value = ownership.stateFor(entry);
      value.flag0 = 1;
      value.identifier = 19;
    }
    if (scenario == "queryRename")
      entry->updateHostName("renamed");
    if (scenario == "unknown")
      item.value.header.type = 20047;
    handler.onMulticastEvent("127.0.0.1", 2222, 3333,
                             scenario == "ignored" ? 0 : 1, &item);
  } else {
    auto &value = ownership.stateFor(entry);
    const bool local = scenario == "local" || scenario == "localRename" ||
                       scenario == "hidden";
    value.flag0 = local;
    value.dirty = local;
    value.changed = scenario == "local" || scenario == "localRename";
    value.flag3 = scenario == "hidden";
    value.lastSeenMilliseconds =
        nowMilliseconds - (scenario == "fresh" ? 7499 : 7500);
    if (scenario == "expired")
      value.missedReplies = 3;
    if (scenario == "sameExpired")
      value.missedReplies = 1;
    else
      value.host = "192.0.2.1";
    auto &singleton = sourceAdapterSingleton().sourcePortState();
    singleton.primaryText = "127.0.0.1";
    if (scenario == "localRename")
      entry->updateHostName("renamed");
    if (scenario == "queryFail")
      sendMode = 2;
    handler.processDiscovery();
  }
  std::cout << discoveryState.entries.count() << '|';
  for (std::size_t i = 0; i < reply.trace.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << reply.trace[i];
  }
  std::cout << '|';
  bool first = true;
  auto printEvent = [&](EventItem &item, int port) {
    const auto &event = item.getData();
    if (!first)
      std::cout << ';';
    first = false;
    std::cout << event.type << ',' << event.routeA << ',' << event.routeB << ','
              << port << ',';
    if (auto *alive =
            dynamic_cast<TypedEventItem<DiscoveryAliveEvent> *>(&item))
      std::cout << alive->value.strings[3].data();
  };
  while (std::unique_ptr<EventItem> item{outgoing.retrieveEvent()})
    printEvent(*item, -1);
  if (!sentFrame.empty()) {
    std::unique_ptr<EventItem> item{
        factory.read(reinterpret_cast<const char *>(sentFrame.data() + 6),
                     sentFrame.size() - 6)};
    if (!item)
      return 40;
    printEvent(*item, lastDestinationPort);
  }
  std::cout << '|';
  if (discoveryState.entries.count()) {
    auto &value = ownership.stateFor(discoveryState.entries.at(0));
    std::cout << unsigned(value.flag0) << ',' << unsigned(value.dirty) << ','
              << unsigned(value.changed) << ',' << unsigned(value.flag3) << ','
              << unsigned(value.flag4) << '|'
              << static_cast<std::uint32_t>(value.identifier) << '|'
              << value.versionWord << '|' << value.lastSeenMilliseconds << '|'
              << value.missedReplies << '|' << value.displayName.str();
  } else
    std::cout << "deleted";
  std::cout << '|' << discoveryState.counter28 << '\n';
  connection.cleanup();
  return 0;
}
int adapterProbe() {
  using namespace presonus::uc;
  using namespace Core::Sockets;
  EventFactory factory;
  CclAdapterServices services;
  AdapterHandlerState adapterState(services);
  adapterState.cacheValid = 1;
  adapterState.storage.count = 1;
  adapterState.storage.values[0].setIP(127, 0, 0, 1);
  AdapterHandler adapter(AdapterSourcePortTag{}, adapterState);
  OwnedEventQueueState ownedQueue(
      nullptr,
      [](void *, const Event &, QueueValueKind) -> void * { std::abort(); });
  EventQueue outgoing(ownedQueue);
  BasicConnectionState queue;
  queue.queue = &outgoing;
  queue.factory = &factory;
  queue.storage = &ownedQueue.view;
  queue.context = &ownedQueue;
  queue.append = [](void *p, EventItem *item) {
    static_cast<OwnedEventQueueState *>(p)->append(item);
  };
  MulticastConnectionState state(queue, adapter, adapterState);
  state.broadcast.setIP(255, 255, 255, 255, 47809);
  state.boundPort = 4444;
  MulticastConnection connection(MulticastSourcePortTag{}, state);
  MulticastDatagramProvider provider(connection);
  Socket socket(kInternet, kDatagram, kUDP);
  AdapterIPAddress address;
  address.setIP(127, 0, 0, 1, 5555);
  DiscoveryAliveEvent alive;
  alive.header = {17473, 292, 7, 0};
  auto &codec = DefaultFactoryProvider<DiscoveryAliveEventClass>::get();
  codec.bind(alive);
  if (!provider.writeEvent(socket, address, alive.header) ||
      sentFrame.size() < 6 || sentFrame[0] != 'U' || sentFrame[1] != 'C' ||
      sentFrame[4] != 0x5c || sentFrame[5] != 0x11)
    return 10;
  const auto frame = sentFrame;
  sendMode = 1;
  if (provider.writeEvent(socket, address, alive.header))
    return 11;
  sendMode = 2;
  if (provider.writeEvent(socket, address, alive.header))
    return 12;
  sendMode = 0;
  codec.unbind(alive);
  Sink first, last;
  last.handled = true;
  state.receivers.add(&first);
  state.receivers.add(&last);
  provider.bindReceiver(first, first);
  provider.bindReceiver(last, last);
  const int destroyedBefore = destroyedItems;
  receiveFrame = frame;
  if (!provider.readEvent(socket) || destroyedItems != destroyedBefore ||
      first.calls != 1 || last.calls != 1 || !last.retained)
    return 13;
  if (last.retained->getData().routeA != 7)
    return 14;
  last.retained.reset();
  if (destroyedItems != destroyedBefore + 1)
    return 21;
  last.handled = false;
  receiveFrame = frame;
  if (!provider.readEvent(socket) || destroyedItems != destroyedBefore + 2 ||
      last.retained || last.calls != 2)
    return 15;
  first.throwBeforeHandling = true;
  const int beforeThrow = destroyedItems;
  receiveFrame = frame;
  try {
    provider.readEvent(socket);
    return 50;
  } catch (const std::logic_error &) {
  }
  if (destroyedItems != beforeThrow + 1)
    return 51;
  first.throwBeforeHandling = false;
  state.receivers.resize(0);
  state.receiverBindings.resize(0);
  Sink unknown;
  state.receivers.add(&unknown);
  const int beforeUnknown = destroyedItems;
  receiveFrame = frame;
  try {
    provider.readEvent(socket);
    return 52;
  } catch (const std::logic_error &) {
  }
  if (destroyedItems != beforeUnknown + 1)
    return 53;
  receiveFrame = {'X', 'X'};
  if (provider.readEvent(socket))
    return 16;
  receiveFrame = {'U', 'C', 0, 2};
  if (!provider.readEvent(socket))
    return 17;
  if (provider.readEvent(socket) || !socket.wouldBlockOperation(false))
    return 18;
  state.receivers.resize(0);
  state.receiverBindings.resize(0);
  DiscoveryEntryOwnership discoveryOwnership;
  DiscoveryHandlerState discoveryState;
  discoveryState.ownership = &discoveryOwnership;
  discoveryState.browsing = 1;
  DiscoveryReply discoveryReply;
  discoveryState.reply = &discoveryReply;
  discoveryState.connection = &connection;
  UDPDiscoveryHandler discovery(DiscoverySourcePortTag{}, discoveryState);
  state.receivers.add(&discovery);
  auto remoteFrame = frame;
  remoteFrame[4] = 0xae;
  remoteFrame[5] = 8;
  receiveFrame = remoteFrame;
  if (!provider.readEvent(socket) || discoveryReply.added != 1 ||
      !discovery.find("127.0.0.1", 2222, 7))
    return 22;
  receiveFrame = remoteFrame;
  if (!provider.readEvent(socket) || discoveryReply.added != 1)
    return 23;
  Event leave{17484, 16, 7, 0};
  if (!provider.writeEvent(socket, address, leave))
    return 24;
  receiveFrame = sentFrame;
  receiveFrame[4] = 0xae;
  receiveFrame[5] = 8;
  if (!provider.readEvent(socket) || discoveryReply.removed != 1 ||
      discoveryState.entries.count() != 0 || discoveryOwnership.count() != 0)
    return 25;
  DiscoveryDescriptor description;
  description.word9 = 19;
  description.info.flags = 3;
  description.info.strings = {
      "kind", "vendor", "{04030201-0605-0807-090A-0B0C0D0E0F10}", "model"};
  description.addresses[1] = "display";
  void *local = nullptr;
  if (!discovery.registerServer(local, description, 0) || !local ||
      !discovery.findLocal(19))
    return 26;
  nowMilliseconds = 10000;
  discovery.processDiscovery();
  if (discoveryReply.registered != 1 || outgoing.isEmpty())
    return 27;
  state.unicastEnabled = 1;
  state.unicastStorage.sockets[0] = new Socket(kInternet, kDatagram, kUDP);
  state.unicastStorage.count = 1;
  const int sendBefore = sendCalls;
  connection.process(true);
  if (!outgoing.isEmpty() || sendCalls != sendBefore + 1) {
    std::cerr << "send failure queue=" << outgoing.isEmpty()
              << " sent=" << sendCalls << " before=" << sendBefore << "\n";
    return 28;
  }
  discovery.unregisterServer(local);
  if (discoveryOwnership.count() != 0 || discoveryState.entries.count() != 0)
    return 29;
  connection.process(true);
  ParamValueEvent parameter;
  parameter.header = {20566, 0, 3, 4};
  std::strcpy(parameter.path.data(), "/meter");
  parameter.index = 7;
  parameter.valueBits = 0x12345678;
  auto &parameterCodec = DefaultFactoryProvider<ParamValueEventClass>::get();
  parameterCodec.bind(parameter);
  char expectedPayload[256]{};
  int expectedLength =
      factory.write(expectedPayload, sizeof(expectedPayload), parameter.header);
  if (!connection.sendEvent(parameter.header))
    return 43;
  parameterCodec.unbind(parameter);
  connection.process(true);
  if (expectedLength <= 0 ||
      sentFrame.size() != static_cast<std::size_t>(expectedLength + 6) ||
      std::memcmp(sentFrame.data() + 6, expectedPayload, expectedLength) != 0)
    return 44;
  LoopbackQueryDataFactoryCodec::value_type payload;
  const unsigned char data[] = {1, 2, 3, 4, 5};
  payload.header = {19537, 24, 9, 0};
  payload.data = data;
  payload.sizeBits = 5;
  auto &dataCodec =
      DefaultFactoryProvider<DataEventClass<LoopbackQueryEvent, 19537>>::get();
  dataCodec.bind(payload);
  expectedLength =
      factory.write(expectedPayload, sizeof(expectedPayload), payload.header);
  if (!connection.sendEvent(payload.header))
    return 45;
  dataCodec.unbind(payload);
  connection.process(true);
  if (expectedLength <= 0 ||
      sentFrame.size() != static_cast<std::size_t>(expectedLength + 6) ||
      std::memcmp(sentFrame.data() + 6, expectedPayload, expectedLength) != 0)
    return 46;
  connection.cleanup();
  state.receivers.resize(0);
  adapterState.storage.values[0] = AdapterIPAddress{};
  address.setIP(127, 0, 0, 1, 5555);
  provider.normalizeAddress(adapter, address);
  if (!address.isNull() || address.port != 0)
    return 19;
  AdapterIPAddress ipv6(kInternetV6);
  ipv6.ipv6.address[15] = 1;
  ipv6.port = 7654;
  ipv6.ipv6.flowinfo = 19;
  ipv6.ipv6.scopeid = 7;
  provider.normalizeAddress(adapter, ipv6);
  if (ipv6.family != kInternet || !ipv6.isNull() || ipv6.port != 0 ||
      ipv6.ipv6.flowinfo != 0 || ipv6.ipv6.scopeid != 0)
    return 47;
  adapterState.storage.values[0].setIP(127, 0, 0, 1, 9999);
  address.setIP(127, 0, 0, 1, 1111);
  if (!provider.isLocalAddress(adapter, address))
    return 48;
  AdapterIPAddress other(kInternetV6);
  other.ipv6.address[15] = 1;
  if (provider.isLocalAddress(adapter, other))
    return 49;
  adapterState.storage.values[0] = AdapterIPAddress{};
  adapterState.cacheValid = 0;
  address.setIP(127, 0, 0, 1, 5555);
  provider.normalizeAddress(adapter, address);
  if (!address.isLoopback() || address.port != 5555)
    return 20;
  std::cout << "offline adapter: real CCL serialization, short/error send, "
               "receive, ownership, unknown/truncated frame, would-block and "
               "normalization passed\n";
  return 0;
}
int main(int argc, char **argv) {
  if (argc == 2 && std::string(argv[1]) == "default-queue-process")
    return defaultQueueProcessProbe();
  if (argc == 2 && std::string(argv[1]) == "borrowed-query")
    return borrowedQueueQueryProbe();
  if (argc == 3 && std::string(argv[1]) == "process")
    return processProbe(argv[2]);
  if (argc == 4 && std::string(argv[1]) == "control")
    return controlProbe(argv[2], argv[3]);
  if (argc == 3 && std::string(argv[1]) == "lifecycle")
    return lifecycleProbe(argv[2]);
  if (argc == 2 && std::string(argv[1]) == "adapters")
    return adapterProbe();
  if (argc != 3)
    return 2;
  presonus::uc::DiscoveryEntryOwnership ownership;
  presonus::uc::DiscoveryHandlerState state;
  state.ownership = &ownership;
  Reply reply;
  state.reply = &reply;
  Handler handler(presonus::uc::DiscoverySourcePortTag{}, state);
  DiscoveryAliveEvent event;
  event.header.type = 17473;
  event.header.routeA = 0x12345678;
  event.versionBits = 0x81234567;
  if (std::string(argv[2]) == "1") {
    const unsigned char uid[16] = {1, 2,  3,  4,  5,  6,  7,  8,
                                   9, 10, 11, 12, 13, 14, 15, 16};
    std::memcpy(&event.extensionBits, uid, 16);
  }
  for (int i = 0; i < 4; ++i) {
    event.strings[i].fill('S');
    std::string s = "field" + std::to_string(i);
    std::memcpy(event.strings[i].data(), s.c_str(), s.size() + 1);
  }
  auto *entry = handler.addServer(argv[1], 2345, 6789, event);
  auto &value = ownership.stateFor(entry);
  if (reply.seen != entry || state.entries.count() != 1 ||
      state.entries.at(0) != entry || ownership.count() != 1)
    return 3;
  for (int i = 0; i < 4; ++i)
    if (std::memcmp(value.attributes.strings[i].str(), event.strings[i].data(),
                    64) != 0)
      return 4;
  std::cout << '|' << value.host.str() << '|' << value.port << '|'
            << value.replyPort << '|' << value.identifier << '|'
            << value.versionWord << '\n';
}
