#pragma once
#include "presonus/uc/server_implementation.hpp"
#include "presonus/uc/server_parameter_codecs.hpp"
#include <memory>

#include "core/public/coretypes.h"
#include "presonus/uc/ServerComponent.hpp"

namespace Presonus::UC {

struct BinaryEvent;
struct MusicInputEvent;
struct TimeCodeEvent;
class NetworkManager;

// Portable primary-component subset. Native secondary bases and lifecycle are
// outside this interface.
class ServerRootComponent : public ServerComponent {
public:
  using ServerComponent::ServerComponent;
  // Independent ownership setup. The implementation and its borrowed services
  // must satisfy their actual source-port contract. Native embedded +0x88
  // storage/layout is not reproduced by this owning composition.
  struct SourcePortOwnedImplementation {};
  ServerRootComponent(SourcePortOwnedImplementation, const char *name,
                      std::unique_ptr<ServerImplementation> implementation);
  ~ServerRootComponent() override;

  DECLARE_CORE_CLASS_(0x53765274, ServerRootComponent)
  void *castTo(int typeId) override;
  ServerRootComponent *getRoot() override;
  ServerImplementation *sourcePortServerImplementation() const {
    return ownedImplementation_.get();
  }
  void bindSourcePortParameterSender(NetworkManager &, int serverIdentifier);
  const presonus::uc::ServerParameterCodecs &sourcePortParameterCodecs() const {
    return parameterCodecs_;
  }
  bool sourcePortParameterNotificationsSuppressed() const {
    return parameterNotificationsSuppressed_;
  }
  void sourcePortSuppressParameterNotifications(bool value) {
    parameterNotificationsSuppressed_ = value;
  }
  Core::abs_time getSystemTime() const;
  void receiveEvent(const BinaryEvent &);
  void receiveEvent(const MusicInputEvent &);
  void receiveEvent(const TimeCodeEvent &);
  void clientsChanged();
  void networkActivity();

private:
  std::unique_ptr<ServerImplementation> ownedImplementation_;
  presonus::uc::ServerParameterCodecs parameterCodecs_;
  // Independent source-port gate for native root byte+0x90; meaning/layout
  // unproved.
  bool parameterNotificationsSuppressed_ = false;
};

} // namespace Presonus::UC
