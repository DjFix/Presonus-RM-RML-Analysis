#pragma once
#include "presonus/uc/parameter_events.hpp"
namespace Presonus::UC {
class EventFactory;
}
namespace presonus::uc {
class BasicConnectionTypedValues;
// Root-owned references to real factory-owned codecs. These are not callback
// substitutes. The default EventFactory and NetworkManager services must
// outlive root dispatch. Serialized access and stable bound payload addresses
// required.
struct ServerParameterCodecs {
  ParamValueFactoryCodec *value = nullptr;
  ParamStringFactoryCodec *text = nullptr;
  ParamColorFactoryCodec *color = nullptr;
  ParamRangeFactoryCodec *range = nullptr;
  ParamStringListFactoryCodec *list = nullptr;
  BasicConnectionTypedValues *queueValues = nullptr;
  bool ready() const {
    return value && text && color && range && list && queueValues;
  }
  static ServerParameterCodecs fromDefaultFactory(Presonus::UC::EventFactory &,
                                                  BasicConnectionTypedValues &);
};
} // namespace presonus::uc
