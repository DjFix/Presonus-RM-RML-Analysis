#pragma once
#include "presonus/uc/server_implementation.hpp"
#include <memory>

#include "core/public/coretypes.h"
#include "presonus/uc/ServerComponent.hpp"

namespace Presonus::UC {

struct BinaryEvent;
struct MusicInputEvent;
struct TimeCodeEvent;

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
  ServerRootComponent *getRoot();
  Core::abs_time getSystemTime() const;
  void receiveEvent(const BinaryEvent &);
  void receiveEvent(const MusicInputEvent &);
  void receiveEvent(const TimeCodeEvent &);
  void clientsChanged();
  void networkActivity();

private:
  std::unique_ptr<ServerImplementation> ownedImplementation_;
};

} // namespace Presonus::UC
