#pragma once
#include "core/portable/corecomponent.h"
namespace Presonus::UC {
class MessageAttributes;
class ServerRootComponent;
// Intentional source port: actual pinned CCL base, not original ARM layout.
class ServerComponent : public Core::Portable::Component {
public:
  using Core::Portable::Component::Component;
  explicit ServerComponent(const char *name = "");
  ~ServerComponent() override;
  DECLARE_CORE_CLASS_(0x5376436f, ServerComponent)
  void *castTo(int typeId) override;
  virtual ServerRootComponent *getRoot();
  void paramChanged(Core::Portable::Parameter *, int) override;
  bool hasServerData() const;
  // Portable default hook. Exact original declaration remains unresolved.
  void notify(const MessageAttributes &);

protected:
  // Independent source state corresponding to the native byte cleared after
  // base construction and consulted by writeAll. Original declaration unknown.
  bool serverDataSuppressed_ = false;
};
} // namespace Presonus::UC
