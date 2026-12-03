#pragma once

#include "presonus/uc/message_queue.hpp"
#include "presonus/uc/server_registrar.hpp"

namespace presonus::uc {
struct NetworkListenerPortTag {};
} // namespace presonus::uc

namespace Presonus::UC {

// Portable local callback and queue lifetime composition. The original default
// constructor, network registration, remaining virtuals and ARM layout are
// outside this implementation. Callback return declarations remain unresolved.
class NetworkListener : public INetworkListener {
public:
  explicit NetworkListener(presonus::uc::NetworkListenerPortTag);
  virtual ~NetworkListener();

  void onServerAvailable(int identifier, const ServerInfo &info) override;
  void onServerUnavailable(int identifier) override;
  void onServerChanged(int identifier) override;

  // Independent local queue access. The caller owns each retrieved message.
  MessageQueue &sourcePortQueue() { return queue_; }

private:
  void enqueueServerNotification(const char *messageID, int identifier);

  MessageQueue queue_;
};

} // namespace Presonus::UC
