#include "presonus/mixer/ChannelParamTagFilter.hpp"
#include "presonus/mixer/ChannelPresetFilter.hpp"
#include "presonus/mixer/FxPresetFilter.hpp"
#include "presonus/mixer/GEQPresetFilter.hpp"
#include "presonus/mixer/MixerComponent.hpp"
#include <stdexcept>
namespace Presonus::Mixer {
Core::Portable::IStorageFilter *
MixerComponent::getFilter(MixerComponentBase::Filter filter,
                          Core::Portable::Component *target) {
  // Function-local statics preserve original process-wide identities and
  // first successful settings capture. C++ guards retry after exceptions.
  // Target rebinding and settings mutation require external serialization;
  // this portable model does not establish original ARM layout or return type.
  switch (static_cast<unsigned>(filter.selector)) {
  case 0:
    if (!sceneFilter_)
      throw std::logic_error("MixerComponent requires filter-state binding");
    sceneFilter_->refresh();
    return sceneFilter_.get();
  case 1: {
    static ChannelParamTagFilter f(18, -1);
    return &f;
  }
  case 2: {
    static ChannelParamTagFilter f(18, 0);
    return &f;
  }
  case 3: {
    static ChannelParamTagFilter f(2, -1);
    return &f;
  }
  case 4: {
    auto capture = [this](int tag) {
      if (!filterBase_ || !filterBase_->sceneSettings)
        throw std::logic_error("MixerComponent requires preset settings");
      return filterBase_->sceneSettings->getParameterByTag(tag);
    };
    // Three independent native guards: retain earlier successful captures if
    // a later initialization throws. A captured null is also final.
    static auto *equalizer = capture(46);
    static auto *gate = capture(47);
    static auto *compressor = capture(48);
    static ChannelPresetFilter f(nullptr, equalizer, gate, compressor);
    f.setTarget(target);
    return &f;
  }
  case 5: {
    static GEQPresetFilter f;
    return &f;
  }
  case 6:
  case 7: {
    static FxPresetFilter f;
    return &f;
  }
  default: {
    static ChannelParamTagFilter dummy(18, -1);
    return &dummy;
  }
  }
}
} // namespace Presonus::Mixer
