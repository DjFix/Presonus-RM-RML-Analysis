#pragma once
#include "presonus/MappablePageComponent.hpp"
namespace Presonus::Surface {
// Source-port lifecycle binding to the existing real CCL-backed Mappable base.
// Native constructor calls populate its borrowing alias roster before teardown.
// Original complete construction, layout, returns and ARM ABI remain
// unresolved.
class MixSettingsPageComponent : public Presonus::MappablePageComponent {
public:
  using MappablePageComponent::MappablePageComponent;
  MixSettingsPageComponent() : MappablePageComponent("") {}
  void paramChanged(Core::Portable::Parameter *parameter, int message) override;
};
} // namespace Presonus::Surface
