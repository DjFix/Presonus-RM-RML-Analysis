#pragma once
#include "core/public/corevector.h"
#include "presonus/uc/ServerComponent.hpp"
namespace Presonus {
class LinkableComponent;
}
namespace Presonus::Mixer {
class DCALevelHandler;
class FilterGroupComponent;
// Intentional portable state: native destroys pointer-vector storage, then the
// Component base. Pointees are borrowed. Original layout/ARM ABI is unresolved.
class ChannelDCAComponent : public Presonus::UC::ServerComponent {
public:
  struct SourcePortConstruction {};
  explicit ChannelDCAComponent(SourcePortConstruction) {}
  // The link state and non-null handler entries used by group updates are
  // borrowed. For live operations, the link must outlive this component.
  ChannelDCAComponent(SourcePortConstruction, LinkableComponent &link)
      : link_(&link) {}
  ~ChannelDCAComponent() override;
  Core::Vector<DCALevelHandler *> &sourcePortHandlers() { return handlers_; }

  // The original ordinary return declarations remain unresolved.
  void addDCAMaster(FilterGroupComponent *group);
  void removeDCAMaster(FilterGroupComponent *group);
  void onDCAChange(int index);

private:
  LinkableComponent *link_ = nullptr;
  Core::Vector<DCALevelHandler *> handlers_;
};
} // namespace Presonus::Mixer
