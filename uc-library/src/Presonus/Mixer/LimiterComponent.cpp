#include "presonus/mixer/LimiterComponent.hpp"

#include "presonus/dsp/ControllerInfo.hpp"
#include "presonus/dsp/LimiterController.hpp"
#include "presonus/mixer/AudioComponent.hpp"
#include <iterator>
#include <utility>

namespace Presonus::Mixer {
namespace {
using Core::Portable::ParamInfo;

// RM/RML 13731 table at 0x1727f8, expressed in the pinned CCL source type.
constexpr ParamInfo limiterParameters[] = {
    {ParamInfo::kToggle, 0, "limiteron", 0.f, 1.f, 0.f, 0.f, 1.f,
     ParamInfo::kStorable | ParamInfo::kLinkable | ParamInfo::kUserFlag1, "",
     nullptr, nullptr, "Limiter On", "LIMITER Power"},
    {ParamInfo::kFloat, 1, "threshold", -28.f, 0.f, 0.f, 0.f, 0.002f,
     ParamInfo::kStorable | ParamInfo::kLinkable | ParamInfo::kUserFlag1,
     "gain", "linear", nullptr, "Threshold", "LIMITER Thresh"},
    {ParamInfo::kFloat, 2, "reduction", -21.f, 0.f, 0.f, 0.f, 0.002f,
     ParamInfo::kReadOnly, "gain", "linear", nullptr, "Reduction", nullptr},
};

std::unique_ptr<AudioComponent> makeAudio(const char *name,
                                          Core::IPropertyHandler *handler,
                                          int controllerId, int channelId) {
  auto controller = std::make_unique<Dsp::LimiterController>(controllerId);
  auto audio = std::make_unique<AudioComponent>(name, controller.get(), handler,
                                                channelId);
  controller.release();
  return audio;
}
} // namespace

class LimiterComponent::ControllerBoundary final
    : public dspcomponent_port::Boundary {
public:
  explicit ControllerBoundary(AudioComponent &audio) : audio_(audio) {}

  int count(Dsp::IController &controller) override {
    return controller.getNumParameters();
  }

  float value(Dsp::IController &controller, int tag) override {
    return controller.getValue(tag);
  }

  void set(Dsp::IController &controller, int tag, float value) override {
    controller.setValue(tag, value);
  }

  unsigned flags(Dsp::IController &controller) override {
    return static_cast<Dsp::LimiterController &>(controller)
        .sourceState()
        .word20;
  }

  void acknowledge(Dsp::IController &controller) override {
    controller.flushParameterChanges();
  }

  bool readout(Dsp::IController &controller, int ordinal) override {
    Dsp::ParamInfo info;
    controller.getParameterInfo(info, ordinal);
    return (info.flags & 1u) != 0;
  }

  int load(const Core::Portable::InputStorage &storage) override {
    return audio_.coreComponent().load(storage);
  }

  void idle() override { audio_.coreComponent().onIdle(); }

  void changed(Core::Portable::Parameter *parameter, int reason) override {
    audio_.coreComponent().paramChanged(parameter, reason);
  }

private:
  AudioComponent &audio_;
};

LimiterComponent::LimiterComponent(SourcePortConstruction, const char *name)
    : Core::Portable::Component(name) {}

LimiterComponent::LimiterComponent(AdoptAudioComponent,
                                   std::unique_ptr<AudioComponent> audio,
                                   const char *name)
    : Core::Portable::Component(name), audio_(std::move(audio)) {}

LimiterComponent::LimiterComponent(const char *name,
                                   Core::IPropertyHandler *handler,
                                   int controllerId, int channelId)
    : Core::Portable::Component(name),
      audio_(makeAudio(name, handler, controllerId, channelId)) {
  boundary_ = std::make_unique<ControllerBoundary>(*audio_);
  audio_->bind(*boundary_);
  auto &component = audio_->coreComponent();
  auto &parameters = audio_->parameters();
  parameters.reserve(std::size(limiterParameters));
  component.addParameters(limiterParameters, std::size(limiterParameters));
  for (int i = 0; i < component.countParameters(); ++i)
    parameters.push_back(component.getParameterAt(i));
  audio_->syncValues(true);
  auto *reduction = component.getParameterByTag(2);
  reduction->setFeedbackNeeded(false);
  audio_->removeReadout(reduction);
}

LimiterComponent::~LimiterComponent() = default;

} // namespace Presonus::Mixer
