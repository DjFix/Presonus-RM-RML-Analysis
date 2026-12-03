#include "core/portable/corecomponent.h"
#include "core/portable/corepersistence.h"
#include "presonus/mixer_state/MixerState.hpp"
#include "presonus/surface/FatChannelClipboard.hpp"

namespace Presonus::Surface {
void FatChannelClipboard::init(Core::Portable::Component *owner) {
  owner_ = owner;
  roster_.removeAll();
  // The firmware crosscasts its owner. Current source-port objects use typed
  // composition; require the explicitly bound actual root identity instead.
  if (!owner || owner != mixerRoot_ || !mixer_)
    return;
  for (int type : {0, 4, 5, 7, 8})
    if (auto *group = mixer_->getChannelGroup(static_cast<ChannelType>(type)))
      roster_.add(group);
}

void FatChannelClipboard::paste() {
  if (!owner_ || !source_)
    return;
  Core::Vector<Core::Portable::Component *> channels(0, 5);
  collectPasteChannels(channels);
  Core::Portable::DefaultAllocatedAttributes attributes;
  Core::Portable::AttributesBuilder builder(attributes);
  CopyPasteFilter filter({});
  Core::Portable::OutputStorage output(builder, &filter);
  output.setMode("ignoreAltMemory");
  source_->save(output);
  Core::Portable::InputStorage input(attributes, &filter);
  input.setMode("ignoreAltMemory");
  for (int i = 0; i < channels.count(); ++i)
    channels.at(i)->load(input);
}
} // namespace Presonus::Surface
