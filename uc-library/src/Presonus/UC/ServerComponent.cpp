#include "presonus/uc/ServerComponent.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
namespace Presonus::UC {
ServerComponent::ServerComponent(const char *name)
    : Core::Portable::Component(name) {
  // Intentional source adaptation of the observed native enable byte.
  // Its original field declaration is unresolved; do not mutate
  // dirty/storageTag.
  paramList.setFeedbackNeeded(true);
}
void *ServerComponent::castTo(int typeId) {
  // Match the native primary-receiver IDs. The upstream IParamObserver ID is
  // intentionally not exposed by this application override.
  return typeId == kTypeID || typeId == 0x436f6d70 ? this : nullptr;
}
ServerRootComponent *ServerComponent::getRoot() {
  for (auto *parent = getParent(); parent; parent = parent->getParent())
    if (auto *root = parent->castTo(ServerRootComponent::kTypeID))
      return static_cast<ServerRootComponent *>(root);
  return nullptr;
}
bool ServerComponent::hasServerData() const {
  // writeAll gates the parameter section on the public count and filters the
  // private flag; storable parameters are a different upstream category.
  return paramList.hasPublicParams() || countChildren() != 0;
}

// Native body resets the base vtables then delegates to Component cleanup.
// The real C++ base destructor invokes pinned upstream child/parameter cleanup.
ServerComponent::~ServerComponent() = default;
void ServerComponent::notify(const MessageAttributes &) {}
} // namespace Presonus::UC
