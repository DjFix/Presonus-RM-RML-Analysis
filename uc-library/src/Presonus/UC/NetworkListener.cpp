#include "presonus/uc/network_listener.hpp"

#include "presonus/uc/message_attributes.hpp"
#include "presonus/uc/network_manager_services.hpp"
#include <array>
#include <cstdint>
#include <memory>

namespace {

std::unique_ptr<Presonus::UC::MessageAttributes>
makeServerNotification(const char *messageID, int identifier) {
  // The local MessageEvent projection preserves the native identifier word
  // without interpreting any payload data.
  Presonus::UC::MessageEvent event{};
  event.header.routeA = static_cast<std::uint32_t>(identifier);
  auto message = std::make_unique<Presonus::UC::MessageAttributes>(event);
  message->setID(messageID);
  return message;
}

} // namespace

namespace Presonus::UC {

NetworkListener::NetworkListener(presonus::uc::NetworkListenerPortTag)
    : queue_(presonus::uc::MessageQueuePortTag{}) {}

NetworkListener::~NetworkListener() = default;

void NetworkListener::onServerAvailable(int identifier,
                                        const ServerInfo &info) {
  auto message = makeServerNotification("serverAvailable", identifier);
  constexpr std::array keys{"name", "cat", "cid", "pid"};
  for (unsigned i = 0; i < keys.size(); ++i)
    message->set(keys[i], info.strings[i], false);

  message->set("flags", static_cast<std::int32_t>(info.flags));
  queue_.add(message.get());
  message.release();
}

void NetworkListener::onServerUnavailable(int identifier) {
  enqueueServerNotification("serverUnavailable", identifier);
}

void NetworkListener::onServerChanged(int identifier) {
  enqueueServerNotification("serverChanged", identifier);
}

void NetworkListener::enqueueServerNotification(const char *messageID,
                                                int identifier) {
  auto message = makeServerNotification(messageID, identifier);
  queue_.add(message.get());
  message.release();
}

} // namespace Presonus::UC
