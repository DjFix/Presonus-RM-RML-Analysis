#include "presonus/uc/basic_connection_runtime.hpp"
#include "presonus/uc/ccl_bindings.hpp"
#include "presonus/uc/connection_handler.hpp"
#include "presonus/uc/no_member_events.hpp"
#include "presonus/uc/remote_event_sender.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>

namespace {
using namespace Presonus::UC;
using namespace presonus::uc;
using Access = ConnectionSourceAccess;

struct Trace {
  struct Record {
    const char *operation;
    std::uint32_t a;
    std::uint32_t b;
    std::uint32_t c;
  };
  std::array<Record, 64> entries{};
  unsigned count = 0;
  void record(const char *operation, std::uint32_t a = 0, std::uint32_t b = 0,
              std::uint32_t c = 0) {
    assert(count < entries.size());
    entries[count++] = {operation, a, b, c};
  }
  void print() const {
    for (unsigned i = 0; i < count; ++i) {
      const auto &r = entries[i];
      std::printf("%s %u %u %u\n", r.operation, r.a, r.b, r.c);
    }
  }
};

Trace *trace = nullptr;
void *receiver = nullptr;
std::array<void *, 16> trackedSenders{};
void *incomingItem = nullptr;
void *outgoingItem = nullptr;

void observeDelete(void *pointer) {
  if (!trace || !pointer)
    return;
  if (pointer == receiver) {
    trace->record("receiver_delete");
    receiver = nullptr;
  } else if (pointer == incomingItem) {
    trace->record("incoming_free");
    incomingItem = nullptr;
  } else if (pointer == outgoingItem) {
    trace->record("outgoing_free");
    outgoingItem = nullptr;
  } else {
    for (unsigned i = 0; i < trackedSenders.size(); ++i) {
      if (pointer == trackedSenders[i]) {
        trace->record("sender_delete", 100 + i);
        trackedSenders[i] = nullptr;
        break;
      }
    }
  }
}

class Shell final : public Connection {
public:
  using Connection::Connection;
  int kind = 1;
  bool failKind = false;
  int getType() const override {
    if (failKind)
      throw std::logic_error("test virtual getType failure");
    if (trace)
      trace->record("kind", kind,
                    Access::senderCount(const_cast<Shell &>(*this)));
    return kind;
  }
  void getAddress(const char *&, unsigned short &) const override {
    std::abort();
  }
  bool process(bool) override { std::abort(); }
};

struct Item : TypedEventItem<NoOpEvent> {
  const char *label;
  explicit Item(const char *label) : label(label) {
    value.header = {20047, 0, 0, 0};
  }
  ~Item() override {
    if (trace)
      trace->record(label);
  }
};

struct RegistrationAudit {
  EventDispatcherState &state;
  std::array<IEventHandler *, 16> before{};
  static void receive(void *context, DispatcherAudit stage) {
    auto &self = *static_cast<RegistrationAudit *>(context);
    for (unsigned slot = 0; slot < self.before.size(); ++slot) {
      const int id = 100 + slot;
      auto *handler = self.state.handlers.lookup(id);
      if (stage == DispatcherAudit::HandlerLock)
        self.before[slot] = handler;
      if (stage != DispatcherAudit::HandlerUnlock || !trace)
        continue;
      if (!self.before[slot] && handler) {
        auto *sender = dynamic_cast<RemoteEventSender *>(handler);
        assert(sender && sender->sourcePortIDs().local == 0);
        trace->record("register", sender->sourcePortIDs().remote,
                      self.state.externalIDs.contains(id), id);
        trackedSenders[slot] = sender;
      } else if (self.before[slot] && !handler) {
        trace->record("unregister", id);
      }
    }
  }
};

int intBits(std::uint32_t value) {
  int result;
  static_assert(sizeof(value) == sizeof(result));
  std::memcpy(&result, &value, sizeof(result));
  return result;
}

void inspectRoster(Connection &connection, EventDispatcherState &state) {
  for (int i = 0; i < Access::senderCount(connection); ++i) {
    auto &sender = Access::senderAt(connection, i);
    const auto &ids = sender.sourcePortIDs();
    assert(state.handlers.lookup(ids.local) == &sender);
    std::printf("roster %u %d %d\n", ids.remote, ids.local,
                state.externalIDs.contains(ids.local));
  }
}

void exerciseDispatch(Connection &connection, EventDispatcher &dispatcher,
                      RemoteEventSender &sender) {
  auto *item = new Item("dispatch");
  item->value.header.routeB = sender.sourcePortIDs().local;
  dispatcher.dispatchOne(item);
  auto &storage = BasicConnectionSourceAccess::storage(connection);
  assert(storage.items->getFirst() == item);
  assert(item->value.header.routeB == sender.sourcePortIDs().remote);
  BasicConnectionSourceAccess::queue(connection).flush();
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __wrap__ZdlPv(void *pointer) {
  observeDelete(pointer);
  __real__ZdlPv(pointer);
}
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  observeDelete(pointer);
  __real__ZdlPvm(pointer, size);
}

extern "C" void originalConnectionD0(Presonus::UC::Connection *) asm(
    "_ZN8Presonus2UC10ConnectionD0Ev");
extern "C" void originalConnectionD1(Presonus::UC::Connection *) asm(
    "_ZN8Presonus2UC10ConnectionD1Ev");
extern "C" void originalConnectionD2(Presonus::UC::Connection *) asm(
    "_ZN8Presonus2UC10ConnectionD2Ev");

int main() {
  using namespace Presonus::UC;
  using namespace presonus::uc;
  std::string operation;
  int kind;
  std::int64_t remote;
  int initialCount;
  if (!(std::cin >> operation >> kind >> remote >> initialCount))
    return 2;
  ConnectionHandlerState handlerState;
  ConnectionHandler handler(handlerState);
  try {
    Shell missing(handler, 42);
    std::abort();
  } catch (const std::logic_error &) {
  }
  CclFactoryRegistry registry(32);
  NoOpFactoryCodec codec;
  codec.registerIn(registry.registry());
  EventFactory factory(registry.registry());
  BasicConnectionTypedValues values;
  BasicConnectionProviderScope providers(factory, values);

  BasicConnectionState borrowedOutgoing;
  ConnectionState borrowedState;
  const ConnectionSenderView borrowedView{&handler, 0xffffffffu, 333};
  borrowedState.senders = &borrowedView;
  borrowedState.senderCount = 1;
  {
    Shell borrowed(borrowedState, borrowedOutgoing);
    assert(borrowed.findSender(-1) == &handler);
    assert(borrowed.findSenderWithLocalID(333) == &handler);
  }
  assert(borrowedState.senders == &borrowedView &&
         borrowedState.senderCount == 1);

  // Let the ordinary owning construction perform singleton initialization.
  {
    Shell first(handler, intBits(remote));
    assert(&Access::dispatcher(first) == &sourceDispatcherSingleton());
  }
  auto &dispatcher = sourceDispatcherSingleton();
  auto &dispatchState = DispatcherSourceAccess::state(dispatcher);
  RegistrationAudit audit{dispatchState};
  dispatchState.auditContext = &audit;
  dispatchState.audit = RegistrationAudit::receive;
  // Exact base-variant ABI entry test: derived test fields are trivial and have
  // no owned resources. Once the Connection base lifetime ends, do not invoke
  // Shell destruction again. This is not original complete-class construction.
  alignas(Shell) unsigned char storage[sizeof(Shell)];
  Shell *shell;
  if (operation == "deleting_destroy") {
    shell = new Shell(handler, intBits(remote));
    receiver = shell;
  } else {
    shell = new (storage) Shell(handler, intBits(remote));
  }
  assert(&Access::handler(*shell) == &handler);
  assert(&Access::dispatcher(*shell) == &dispatcher);
  assert(Access::senderCount(*shell) == 0);
  assert(Access::incoming(*shell).attached && Access::incoming(*shell).lock);
  assert(!Access::incoming(*shell).items->getFirst());
  assert(!shell->hasQueuedEvents());
  assert(BasicConnectionSourceAccess::connectionType(*shell) ==
         intBits(remote));
  shell->kind = kind;
  shell->failKind = true;
  try {
    shell->addSender(27);
    std::abort();
  } catch (const std::logic_error &) {
    assert(Access::senderCount(*shell) == 0);
    assert(!dispatchState.handlers.lookup(100));
  }
  shell->failKind = false;
  std::array<ConnectionSenderView, 16> borrowedLookup{};
  assert(initialCount >= 0 && initialCount <= int(borrowedLookup.size()));
  for (int i = 0; i < initialCount; ++i) {
    std::uint32_t remoteId;
    int localId;
    std::cin >> remoteId >> localId;
    auto *sender = shell->addSender(intBits(remoteId));
    assert(sender->sourcePortIDs().local == localId);
    trackedSenders[localId - 100] = sender;
    borrowedLookup[i] = {sender, remoteId, static_cast<std::uint32_t>(localId)};
  }

  Trace observations;
  trace = &observations;
  if (operation == "lookup_remote" || operation == "lookup_local") {
    const auto key = intBits(remote);
    auto find = [&](const Connection &connection) {
      return operation == "lookup_remote"
                 ? connection.findSender(key)
                 : connection.findSenderWithLocalID(key);
    };
    const auto found = find(*shell);
    borrowedState.senders = borrowedLookup.data();
    borrowedState.senderCount = initialCount;
    Shell borrowed(borrowedState, borrowedOutgoing);
    assert(find(borrowed) == found);
    int index = -1;
    for (int i = 0; i < initialCount; ++i)
      if (borrowedLookup[i].identity == found)
        index = i;
    assert(!found || index >= 0);
    assert(Access::senderCount(*shell) == initialCount &&
           !shell->hasQueuedEvents());
    std::printf("lookup %d\n", index);
  } else if (operation == "add_sender") {
    auto *sender = shell->addSender(intBits(remote));
    assert(sender == &Access::senderAt(*shell, initialCount));
    std::printf("local %d\n", sender->sourcePortIDs().local);
  } else if (operation == "make_local_id") {
    const int id = shell->makeLocalID(intBits(remote));
    assert(shell->makeLocalID(intBits(remote)) == id);
    std::printf("local %d\n", id);
  } else if (operation == "remove_sender") {
    shell->removeSender(intBits(remote));
  } else if (operation == "complete_destroy" || operation == "base_destroy" ||
             operation == "deleting_destroy") {
    auto *incoming = new Item("incoming");
    auto *outgoing = new Item("outgoing");
    incomingItem = incoming;
    outgoingItem = outgoing;
    Access::incoming(*shell).append(incoming);
    assert(shell->queueEvent(outgoing));
    if (operation == "deleting_destroy") {
      originalConnectionD0(static_cast<Connection *>(shell));
      assert(receiver == nullptr);
    } else {
      if (operation == "complete_destroy")
        originalConnectionD1(static_cast<Connection *>(shell));
      else
        originalConnectionD2(static_cast<Connection *>(shell));
    }
    assert(!incomingItem && !outgoingItem);
    for (void *entry : trackedSenders)
      assert(!entry);
    for (int i = 0; i < initialCount; ++i)
      assert(!dispatchState.handlers.lookup(100 + i));
    shell = nullptr;
  } else {
    std::printf("constructed %u 1 1 0\n", static_cast<std::uint32_t>(remote));
  }
  trace = nullptr;
  if (shell) {
    inspectRoster(*shell, dispatchState);
    if (Access::senderCount(*shell))
      exerciseDispatch(*shell, dispatcher, Access::senderAt(*shell, 0));
  }
  observations.print();
  if (shell)
    shell->~Shell();
  dispatchState.audit = nullptr;
  dispatchState.auditContext = nullptr;
}
