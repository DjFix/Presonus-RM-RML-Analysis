#include "presonus/mixer/ChannelDCAComponent.hpp"
#include "presonus/LinkableComponent.hpp"
#include "presonus/mixer/DCALevelHandler.hpp"

namespace Presonus::Mixer {
// Compiler invokes actual pinned Vector storage and ServerComponent/CCL
// cleanup.
ChannelDCAComponent::~ChannelDCAComponent() = default;

void ChannelDCAComponent::addDCAMaster(FilterGroupComponent *group) {
  const int count = handlers_.count();
  for (int index = 0; index < count; ++index) {
    auto *handler = handlers_.at(index);
    handler->addDCAMaster(group);
    handler->onDCAChange(link_->isLinkSlave() != 0);
  }
}

void ChannelDCAComponent::removeDCAMaster(FilterGroupComponent *group) {
  const int count = handlers_.count();
  for (int index = 0; index < count; ++index) {
    auto *handler = handlers_.at(index);
    handler->removeDCAMaster(group);
    handler->onDCAChange(link_->isLinkSlave() != 0);
  }
}

void ChannelDCAComponent::onDCAChange(int index) {
  if (index >= handlers_.count())
    return;
  auto *handler = index < 0 ? handlers_.getError() : handlers_.at(index);
  if (handler)
    handler->onDCAChange(link_->isLinkSlave() != 0);
}
} // namespace Presonus::Mixer
