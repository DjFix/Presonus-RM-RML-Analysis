#pragma once
#include "core/public/corevector.h"
#include "presonus/uc/network_listener.hpp"
namespace Presonus::UC {
class NetworkItem;
}
namespace presonus::uc {
// Independent synchronous source-port API, not INetworkClientObserver.
// Observers and the vector must remain stable throughout dispatch.
class NetworkAccessObserver {
public:
  virtual ~NetworkAccessObserver() = default;
  virtual void acquired(Presonus::UC::NetworkItem &) = 0;
  virtual void released(Presonus::UC::NetworkItem &) = 0;
};
} // namespace presonus::uc
namespace Presonus::UC {
// Local-queue source port. No original layout, return declaration or ARM ABI
// claim; startup, discovery, shutdown and server allocation remain excluded.
class NetworkClientManager : public NetworkListener {
public:
  NetworkClientManager();
  ~NetworkClientManager() override;
  NetworkClientManager(const NetworkClientManager &) = delete;
  NetworkClientManager &operator=(const NetworkClientManager &) = delete;
  void accessAcquired(NetworkItem &);
  void accessReleased(NetworkItem &);
  void subscribe(presonus::uc::NetworkAccessObserver &);
  void unsubscribe(presonus::uc::NetworkAccessObserver &);
  int subscriptionCount() const { return observers_.count(); }

private:
  friend struct NetworkLifecycleProbe;
  Core::Vector<presonus::uc::NetworkAccessObserver *> observers_;
  Core::Vector<NetworkItem *> items_; // storage only; pointees are borrowed
};
} // namespace Presonus::UC
