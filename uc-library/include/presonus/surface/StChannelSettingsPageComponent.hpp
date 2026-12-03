#pragma once
#include "presonus/MappablePageComponent.hpp"
namespace Presonus::Surface {
// Source-port lifetime binding to the actual CCL-backed Mappable alias roster.
// Original complete construction, layout and ARM ABI remain unresolved.
class StChannelSettingsPageComponent : public Presonus::MappablePageComponent {
public:
  struct SourcePortConstruction {};
  explicit StChannelSettingsPageComponent(SourcePortConstruction)
      : MappablePageComponent("") {}
  void paramChanged(Core::Portable::Parameter *, int) override;
};
} // namespace Presonus::Surface
