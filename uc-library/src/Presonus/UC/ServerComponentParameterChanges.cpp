#include "presonus/uc/ServerComponent.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
#include "presonus/uc/basic_connection_runtime.hpp"
#include <algorithm>
#include <bit>
#include <cstring>
#include <stdexcept>
namespace Presonus::UC {
namespace {
template <class Codec, class Payload>
void sendBound(ServerImplementation &server, Codec &codec, Payload &payload,
               presonus::uc::BasicConnectionTypedValues &values) {
  auto provenance = values.bind(payload);
  codec.bind(payload);
  struct Unbind {
    Codec &codec;
    Payload &payload;
    ~Unbind() { codec.unbind(payload); }
  } unbind{codec, payload};
  server.sendToClients(payload.header, 0);
}
template <class Payload>
void commonPayload(Payload &event, unsigned type, unsigned size,
                   const Core::CString256 &path,
                   const Core::Portable::Parameter &parameter) {
  event.header = {type, size, 0, 0};
  path.copyTo(event.path.data(), static_cast<int>(event.path.size()));
  event.index = static_cast<unsigned short>(!parameter.isEnabled());
}
void copyLabel(std::array<char, 32> &destination, const char *value) {
  Core::ConstString(value ? value : "")
      .copyTo(destination.data(), static_cast<int>(destination.size()));
}
} // namespace
void ServerComponent::paramChanged(Core::Portable::Parameter *parameter,
                                   int msg) {
  using namespace Core::Portable;
  // Native first delegates to real Component for EVERY message, including
  // 0..2/5.
  Core::Portable::Component::paramChanged(parameter, msg);
  if ((msg != Parameter::kChanged && msg != Parameter::kRangeChanged) ||
      !parameter->isPublic())
    return;
  auto *root = getRoot();
  if (!root || root->sourcePortParameterNotificationsSuppressed())
    return;
  auto *server = root->sourcePortServerImplementation();
  if (!server)
    throw std::logic_error(
        "server notification needs initialized root ownership");
  if (!server->hasClients())
    return;
  const auto &codecs = root->sourcePortParameterCodecs();
  if (!codecs.ready())
    throw std::logic_error("server notification codecs are not bound");
  Core::CString256 path;
  getParameterPath(path, parameter);
  if (parameter->isNumeric()) {
    if (msg == Parameter::kRangeChanged) {
      if (auto *list = ListParam::cast(parameter)) {
        ParamStringListEvent event;
        commonPayload(event, 0x504c, 0x498, path, *parameter);
        event.listFieldBits =
            std::bit_cast<std::uint32_t>(parameter->getNormalized());
        std::size_t used = 0;
        const int count = list->getStringCount();
        for (int i = 0; i < count; ++i) {
          if (const char *entry = list->getStringAtUnsafe(i)) {
            const std::size_t n =
                std::min(std::strlen(entry), event.text.size() - 1 - used);
            std::memcpy(event.text.data() + used, entry, n);
            used += n;
            event.text[used] = 0;
          }
          if (i < count - 1 && used < event.text.size() - 1)
            event.text[used++] = '\n';
          event.text[used] = 0;
        }
        sendBound(*server, *codecs.list, event, *codecs.queueValues);
      } else {
        ParamRangeEvent event;
        commonPayload(event, 0x5052, 0xe8, path, *parameter);
        event.wordBits[0] =
            std::bit_cast<std::uint32_t>(parameter->getNormalized());
        event.wordBits[1] = std::bit_cast<std::uint32_t>(parameter->getMin());
        event.wordBits[2] = std::bit_cast<std::uint32_t>(parameter->getMax());
        event.wordBits[4] =
            std::bit_cast<std::uint32_t>(parameter->getDefault());
        if (const auto *formatter = parameter->getFormatter())
          copyLabel(event.labels[1], formatter->getName());
        if (auto *numeric = NumericParam::cast(parameter))
          if (const auto *interpolator = numeric->getInterpolator()) {
            copyLabel(event.labels[0], interpolator->getName());
            event.wordBits[3] =
                std::bit_cast<std::uint32_t>(interpolator->getMidRange());
          }
        sendBound(*server, *codecs.range, event, *codecs.queueValues);
      }
    } else {
      ParamValueEvent event;
      commonPayload(event, 0x5056, 0x98, path, *parameter);
      event.valueBits =
          std::bit_cast<std::uint32_t>(parameter->getNormalized());
      sendBound(*server, *codecs.value, event, *codecs.queueValues);
    }
  } else if (auto *color = ColorParam::cast(parameter)) {
    ParamColorEvent event;
    commonPayload(event, 0x5043, 0x98, path, *parameter);
    event.colorBits = color->getColor();
    sendBound(*server, *codecs.color, event, *codecs.queueValues);
  } else {
    ParamStringEvent event;
    commonPayload(event, 0x5053, 0x194, path, *parameter);
    parameter->toString(event.text.data(), static_cast<int>(event.text.size()));
    sendBound(*server, *codecs.text, event, *codecs.queueValues);
  }
}
} // namespace Presonus::UC
