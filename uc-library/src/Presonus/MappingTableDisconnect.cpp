#include "presonus/ColorMapping.hpp"
#include "presonus/IMainScreenPageController.hpp"
#include "presonus/MappingTable.hpp"
#include "presonus/surface_panel/ControlHelpers.hpp"

namespace Presonus {
void MappingTable::disconnectItem(Item &item) {
  // Pinned CCL requires a live alias. A native null receiver call is recorded
  // by the oracle but intentionally not executed against the source provider.
  if (item.alias)
    item.alias->setOriginal(nullptr);
  if (auto *control = item.control) {
    int mode = Item::translateMode(nullptr);
    if (control->getParameter() != item.alias ||
        control->getParameterMode() != mode)
      control->setParameter(item.alias, mode);
    else if (item.alias)
      control->paramChanged(item.alias, 3);
    else
      control->broadcastValue(0);
  }
  if (auto *control = item.control) {
    if (auto *alias =
            Core::Portable::AliasParam::cast(control->getAltParameter()))
      alias->setOriginal(nullptr);
    else
      control->setAltParameter(nullptr);
  }
  if (auto *control = item.control) {
    if (auto *alias =
            Core::Portable::AliasParam::cast(control->getTertiaryParameter()))
      alias->setOriginal(nullptr);
    else
      control->setTertiaryParameter(nullptr);
  }
  if (auto *control = item.control)
    if (auto *led =
            static_cast<Panel::LEDControl *>(control->castTo(1281713219)))
      led->setColor(ColorMapping::enumFromString(
          Core::ConstString(item.defaultColor.str()),
          static_cast<RGBLedColors>(17)));
  item.setBlinkMode("off");
  item.setInverseMode(false);
}
void MappingTable::disconnectMixerParams() {
  for (int i = 0;; ++i) {
    // Reload roster/count after synchronous callbacks, as the original does.
    const auto entries =
        ownedRoster_
            ? ownedEntries()
            : Core::ConstVector<presonus::mapping::Entry>(entries_, count_);
    if (i >= entries.count())
      break;
    auto &item = *entries[i].item;
    const char *name = entries[i].name;
    if (!delegate_ || !delegate_->isMappableControl(name))
      disconnectItem(item);
  }
  for (int i = 0; i < pageCount_; ++i)
    pages_[i]->disconnectMappables();
}
void MappingTable::disconnectTransportParams() {
  for (int i = 0;; ++i) {
    // Reload roster/count after synchronous callbacks, as the original does.
    const auto entries =
        ownedRoster_
            ? ownedEntries()
            : Core::ConstVector<presonus::mapping::Entry>(entries_, count_);
    if (i >= entries.count())
      break;
    auto &item = *entries[i].item;
    const char *name = entries[i].name;
    if (delegate_ && delegate_->isTransportControl(name))
      disconnectItem(item);
  }
}
} // namespace Presonus
