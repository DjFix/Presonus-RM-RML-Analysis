#include "presonus/mixer/BeastMixerComponent.hpp"
#include "presonus/mixer/OwnedMixerResources.hpp"
namespace Presonus::Mixer {
BeastMixerComponent::BeastMixerComponent(
    SourcePortConstruction,
    std::unique_ptr<presonus::mixer_component_port::OwnedMixerResources>
        resources,
    presonus::mixer_component_port::MixerServices &services)
    : MixerComponent(std::move(resources), services) {}

BeastMixerComponent::~BeastMixerComponent() = default;
} // namespace Presonus::Mixer
