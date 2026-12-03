#pragma once

#include "presonus/uc/ClientSubscription.hpp"
#include "presonus/uc/event_dispatcher.hpp"
#include <memory>
#include <vector>

namespace presonus::uc {
struct ServerRosterAccess;
}

namespace Presonus::UC {
class INetworkManager;
class ServerImplementation : public IEventHandler {
public:
  // Independent offline setup transfers ownership of initialized subscriptions.
  explicit ServerImplementation(
      std::vector<std::unique_ptr<ClientSubscription>> clients);
  ServerImplementation(const ServerImplementation &) = delete;
  ServerImplementation &operator=(const ServerImplementation &) = delete;
  virtual ~ServerImplementation();

  ClientSubscription *findClient(int identifier) const;
  bool hasClient(int identifier) const;
  bool hasClients() const;
  // Original symbol, portable int return spelling; original declaration
  // unproved.
  int sendToClients(Event &, int flags);
  // Explicit borrowed application service binding. Activity callback must reach
  // the actual owning root and every service must outlive this implementation.
  void bindSourcePortSender(INetworkManager &, int serverIdentifier, void *,
                            void (*networkActivity)(void *));

private:
  Core::Vector<ClientSubscription *> clients_;
  INetworkManager *senderManager_ = nullptr;
  int senderIdentifier_ = 0;
  void *activityContext_ = nullptr;
  void (*activity_)(void *) = nullptr;
  friend struct presonus::uc::ServerRosterAccess;
};
} // namespace Presonus::UC
