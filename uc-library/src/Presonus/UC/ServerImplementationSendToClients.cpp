#include "presonus/uc/network_manager_services.hpp"
#include "presonus/uc/server_implementation.hpp"
#include <stdexcept>
namespace Presonus::UC {
void ServerImplementation::bindSourcePortSender(INetworkManager &manager,
                                                int identifier, void *context,
                                                void (*activity)(void *)) {
  if (!activity)
    throw std::invalid_argument("server sender requires actual root activity");
  senderManager_ = &manager;
  senderIdentifier_ = identifier;
  activityContext_ = context;
  activity_ = activity;
}
int ServerImplementation::sendToClients(Event &event, int flags) {
  // Unbound state is an explicit invalid source-port domain, not native
  // success.
  if (!senderManager_ || !activity_)
    throw std::logic_error("server sender services are not bound");
  const int count = clients_.count();
  int result = 0;
  if (count != 0)
    event.routeA = static_cast<std::uint32_t>(senderIdentifier_);
  for (int i = 0; i < count; ++i) {
    event.routeB =
        static_cast<std::uint32_t>(clients_.at(i)->sourcePortIdentifier());
    result = senderManager_->sendEvent(event, flags);
  }
  // Native +0x34 virtual slot resolves to actual root networkActivity; even an
  // empty roster executes it when flags==0. Return remains last send result.
  if (flags == 0)
    activity_(activityContext_);
  return result;
}
} // namespace Presonus::UC
