#include "presonus/uc/NetworkClientManager.hpp"
namespace Presonus::UC {
NetworkClientManager::NetworkClientManager()
    : NetworkListener(presonus::uc::NetworkListenerPortTag{}) {}
NetworkClientManager::~NetworkClientManager() = default;
void NetworkClientManager::subscribe(presonus::uc::NetworkAccessObserver &o) {
  if (observers_.index(&o) < 0)
    observers_.add(&o);
}
void NetworkClientManager::unsubscribe(presonus::uc::NetworkAccessObserver &o) {
  observers_.remove(&o);
}
void NetworkClientManager::accessAcquired(NetworkItem &item) {
  const int count = observers_.count();
  for (int i = 0; i < count; ++i)
    observers_[i]->acquired(item);
}
void NetworkClientManager::accessReleased(NetworkItem &item) {
  const int count = observers_.count();
  for (int i = 0; i < count; ++i)
    observers_[i]->released(item);
}
} // namespace Presonus::UC
