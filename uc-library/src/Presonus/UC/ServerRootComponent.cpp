#include "presonus/uc/ServerRootComponent.hpp"

#include "core/system/coretime.h"

#include <stdexcept>

namespace Presonus::UC {

ServerRootComponent::ServerRootComponent(
    SourcePortOwnedImplementation, const char *name,
    std::unique_ptr<ServerImplementation> implementation)
    : ServerComponent(name), ownedImplementation_(std::move(implementation)) {
  if (!ownedImplementation_)
    throw std::invalid_argument("owned root requires a live implementation");
}

ServerRootComponent::~ServerRootComponent() {
  // The actual app provider is destroyed before primary Component/Core cleanup.
  // Heap materialization is a source-port adaptation, not native embedded ABI.
  ownedImplementation_.reset();
}

void *ServerRootComponent::castTo(int typeId) {
  // The firmware accepts these primary-receiver IDs from its class tables.
  switch (typeId) {
  case kTypeID:
  case 0x5376436f:
  case 0x436f6d70:
    return this;
  default:
    return nullptr;
  }
}

ServerRootComponent *ServerRootComponent::getRoot() { return this; }

Core::abs_time ServerRootComponent::getSystemTime() const {
  // The original application divides the signed nanosecond clock directly.
  return Core::SystemClock::getTime() / 1000000;
}

// These primary callback bodies return without reading the receiver or input.
void ServerRootComponent::receiveEvent(const BinaryEvent &) {}
void ServerRootComponent::receiveEvent(const MusicInputEvent &) {}
void ServerRootComponent::receiveEvent(const TimeCodeEvent &) {}
void ServerRootComponent::clientsChanged() {}
void ServerRootComponent::networkActivity() {}

} // namespace Presonus::UC
