#include "presonus/uc/message_attributes.hpp"
#include "presonus/uc/network_listener.hpp"
#include <array>
#include <cstdint>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>

using namespace Presonus::UC;

namespace {

std::array<std::uintptr_t, 2> watchedMessages{};
std::uintptr_t watchedReceiver = 0;
int messageDeletions = 0;
int receiverDeletions = 0;
bool messagesReleasedBeforeReceiver = true;
int expectedMessageDeletions = 0;

void observeDelete(void *pointer) {
  const auto address = reinterpret_cast<std::uintptr_t>(pointer);
  if (!address)
    return;
  for (const auto watched : watchedMessages)
    if (address == watched)
      ++messageDeletions;
  if (address == watchedReceiver) {
    ++receiverDeletions;
    messagesReleasedBeforeReceiver =
        messageDeletions == expectedMessageDeletions;
  }
}

void seed(NetworkListener &listener, int count) {
  for (int index = 0; index < count; ++index)
    listener.onServerChanged(100 + index);
}

void watch(NetworkListener &listener, int count) {
  seed(listener, count);
  int index = 0;
  const auto &queue = listener.sourcePortQueue();
  for (auto *message : presonus::uc::MessageQueuePortAccess::messages(queue))
    watchedMessages.at(index++) = reinterpret_cast<std::uintptr_t>(message);
  expectedMessageDeletions = count;
  if (index != count)
    std::abort();
  watchedReceiver = reinterpret_cast<std::uintptr_t>(&listener);
}

class DerivedListener final : public NetworkListener {
public:
  using NetworkListener::NetworkListener;
  ~DerivedListener() override;
};

DerivedListener::~DerivedListener() {}

[[gnu::noinline]] void deleteThroughListener(NetworkListener *listener) {
  delete listener;
}

std::uint32_t identifier(const MessageAttributes &message) {
  const auto state =
      presonus::uc::MessageAttributesPortAccess::opaqueState(message);
  std::uint32_t bits = 0;
  for (unsigned index = 0; index < 4; ++index) {
    bits |= std::uint32_t(state[index]) << (8 * index);
    if (state[index + 4])
      std::abort();
  }
  return bits;
}

void printString(const char *value) {
  if (value)
    std::cout << std::quoted(value);
  else
    std::cout << "null";
}

} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPv(void *pointer) {
  observeDelete(pointer);
  __real__ZdlPv(pointer);
}
extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  observeDelete(pointer);
  __real__ZdlPvm(pointer, size);
}

int main(int argc, char **argv) {
  if (argc != 9)
    return 2;
  const std::string_view method = argv[1];
  const int count = std::atoi(argv[2]);
  const int id = std::atoi(argv[3]);
  const auto tag = presonus::uc::NetworkListenerPortTag{};
  if (method == "base_destroy") {
    DerivedListener listener(tag);
    watch(listener, count);
  } else if (method == "complete_destroy") {
    NetworkListener listener(tag);
    watch(listener, count);
  } else if (method == "deleting_destroy") {
    auto *listener = new NetworkListener(tag);
    watch(*listener, count);
    deleteThroughListener(listener);
  } else {
    NetworkListener listener(tag);
    seed(listener, count);
    auto &queue = listener.sourcePortQueue();
    const auto &list = presonus::uc::MessageQueuePortAccess::messages(queue);

    std::array<std::string, 4> backing;
    ServerInfo info;
    info.flags = static_cast<std::uint32_t>(std::strtol(argv[4], nullptr, 10));
    for (unsigned index = 0; index < backing.size(); ++index) {
      const std::string_view input = argv[5 + index];
      if (input != "~") {
        backing[index] = input;
        info.strings[index] = backing[index].c_str();
      }
    }
    MessageAttributes *prior = count ? *list.begin() : nullptr;
    if (method == "on_server_available")
      listener.onServerAvailable(id, info);
    else if (method == "on_server_changed")
      listener.onServerChanged(id);
    else if (method == "on_server_unavailable")
      listener.onServerUnavailable(id);
    else
      return 2;

    for (auto &value : backing) {
      for (auto &letter : value)
        letter = 'X';
    }
    if (prior && *list.begin() != prior)
      return 3;
    constexpr std::array keys{"name", "cat", "cid", "pid"};
    int index = 0;
    while (auto message =
               std::unique_ptr<MessageAttributes>(queue.retrieve())) {
      std::cout << '[';
      printString(message->getID());
      std::cout << ", " << identifier(*message) << ", ";
      if (index == count && method == "on_server_available") {
        std::cout << message->getInt("flags") << ", [";
        for (unsigned key = 0; key < keys.size(); ++key) {
          if (key)
            std::cout << ", ";
          printString(message->getString(keys[key]));
        }
        std::cout << ']';
      } else {
        std::cout << "null, []";
      }
      std::cout << "]\n";
      ++index;
    }
    return index == count + 1 ? 0 : 3;
  }
  std::cout << messageDeletions << ' ' << receiverDeletions << '\n';
  return messagesReleasedBeforeReceiver ? 0 : 4;
}
