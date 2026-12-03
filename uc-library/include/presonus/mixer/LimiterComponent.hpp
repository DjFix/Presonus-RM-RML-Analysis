#pragma once
#include "core/portable/corecomponent.h"
#include <memory>

namespace Core {
struct IPropertyHandler;
}
namespace Presonus::Mixer {
class AudioComponent;
// Partial source port. Real CCL Component and typed queries intentionally
// replace the original intermediate application bases. The host shell
// preserves the existing typed-query entry points.
class LimiterComponent : public Core::Portable::Component {
public:
  DECLARE_CORE_CLASS(0x1732c8, LimiterComponent, Core::Portable::Component)
  struct SourcePortConstruction {};
  explicit LimiterComponent(SourcePortConstruction, const char *name = "");
  // Independent source-port ownership for the observed AudioComponent cleanup.
  struct AdoptAudioComponent {};
  LimiterComponent(AdoptAudioComponent, std::unique_ptr<AudioComponent> audio,
                   const char *name = "");
  // A non-null handler transfers one release obligation to AudioComponent.
  LimiterComponent(const char *name, Core::IPropertyHandler *handler,
                   int controllerId, int channelId);
  ~LimiterComponent() override;

  // The existing shell and the AudioComponent are separate in this source port.
  AudioComponent *sourceAudio() { return audio_.get(); }

private:
  class ControllerBoundary;
  std::unique_ptr<ControllerBoundary> boundary_;
  std::unique_ptr<AudioComponent> audio_;
};
} // namespace Presonus::Mixer
