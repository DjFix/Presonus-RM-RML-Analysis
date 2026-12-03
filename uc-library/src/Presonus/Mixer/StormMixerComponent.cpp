#include "presonus/mixer/StormMixerComponent.hpp"
#include "presonus/mixer/OwnedMixerResources.hpp"

namespace Presonus::Mixer {
StormMixerComponent::StormMixerComponent(
    SourcePortConstruction,
    std::unique_ptr<presonus::mixer_component_port::OwnedMixerResources>
        resources,
    presonus::mixer_component_port::MixerServices &services)
    : MixerComponent(std::move(resources), services) {}

// Native D2 resets dispatch then calls MixerComponent destruction. There is no
// additional derived cleanup in the bounded source port. Compile this unit with
// -fno-sized-deallocation: native D0 calls unsized global operator delete.
StormMixerComponent::~StormMixerComponent() = default;
} // namespace Presonus::Mixer
