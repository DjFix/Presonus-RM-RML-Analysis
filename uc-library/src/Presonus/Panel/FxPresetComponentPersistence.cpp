#include "PresetParameterAccess.hpp"
#include "core/portable/corepersistence.h"
#include "core/public/coreformatter.h"
#include "presonus/mixer/FXComponent.hpp"
#include "presonus/mixer/MixerComponent.hpp"
#include "presonus/panel/FxPresetComponent.hpp"
#include <stdexcept>
namespace Presonus::Panel {
namespace {
Core::Portable::Parameter &named(Core::Portable::Component &c,
                                 const char *name) {
  auto *p = c.lookupParameter(name);
  if (!p)
    throw std::logic_error("missing FX named parameter");
  return *p;
}
} // namespace
Core::Portable::Parameter &FXPresetRecallComponent::createParameter(int tag) {
  static const Core::Portable::ParamInfo infos[] = {
      PARAM_INT_(100, "slot_num", 0, 98, 0, "fxnum", "", 0, 0, "FX Slot Number",
                 nullptr),
      PARAM_STRING_(101, "slot_name", 0, "FX Slot Name", nullptr),
      PARAM_STRING_(102, "loaded_typename", 0, "FX Loaded Type Name", nullptr)};
  if (!getParameterByTag(tag)) {
    for (const auto &info : infos) {
      std::unique_ptr<Core::Portable::Parameter> p;
      if (info.type == Core::Portable::ParamInfo::kString)
        p = std::make_unique<Core::Portable::StringParam>(info);
      else
        p = std::make_unique<Core::Portable::NumericParam>(info);
      paramList.add(p.get());
      p.release();
    }
  }
  return required(*this, tag);
}
FXPresetRecallComponent::FXPresetRecallComponent(
    SourcePortConstruction,
    presonus::fx_preset_recall_port::FxRecallServices &s, const char *name,
    const char *cat, int index, Presonus::Mixer::FXComponent &fx,
    Presonus::Mixer::MixerComponent &mixer)
    : Component(name), services(s), slot(createParameter(100)),
      loaded(named(fx.sourcePortState().parameterOwner, "loaded_num")),
      typeName(createParameter(102)), presetName(createParameter(101)),
      type(fx.sourcePortState().typeParameter), category(cat),
      effectSlot(index) {
  slot.setFormatter(
      Core::FormatterRegistry::find(index > 1 ? "delaynum" : "reverbnum"));
  presetName.setFeedbackNeeded(true);
  observesEffect_ = true;
  loaded.addObserver(this);
  try {
    type.addObserver(this);
  } catch (...) {
    loaded.removeObserver(this);
    throw;
  }
}
bool FxPresetComponent::store() {
  if (!preset || !mixer_ || !effects_)
    throw std::logic_error("FX persistence binding required");
  auto *effect = effects_->at(getFxIndex());
  if (!effect)
    throw std::domain_error("native FX store requires a live selected effect");
  auto *filter = mixer_->getFilter({6}, nullptr);
  Core::Portable::Attributes attributes(
      Core::Portable::AttributeAllocator::getDefault());
  Core::Portable::AttributesBuilder builder(attributes, true);
  Core::Portable::OutputStorage storage(builder, filter);
  // Native ignores the save result and still updates/schedules the preset.
  effect->sourcePortState().parameterOwner.save(storage);
  Core::CString256 name;
  required(*preset, 2).toString(name.getBuffer(), name.getSize());
  const float selected = required(*preset, 0).getValue();
  auto *loaded =
      effect->sourcePortState().parameterOwner.lookupParameter("loaded_num");
  if (!loaded)
    throw std::logic_error("FX requires loaded_num");
  loaded->setValue(selected, false);
  effect->refreshFx(false);
  preset->doPresetSave(name.str(), "", attributes);
  return true;
}
void FxPresetComponent::recallFxPreset(Core::Portable::Parameter *source) {
  if (!preset || !fxParameters)
    throw std::logic_error("FX recall selection binding required");
  auto *const *items = recalls.getItems();
  const int count = recalls.count();
  int index = 0;
  for (; index < count; ++index)
    if (items[index] && source && items[index]->isChildParameter(*source)) {
      items[index]->recallFxPreset();
      break;
    }
  if (auto *selection = fxParameters->getParameterByTag(13))
    selection->setValue(float(index), false);
  if (auto *selected = preset->getParameterByTag(0); selected && source)
    selected->setValue(source->getValue(), false);
}
FXPresetRecallComponent::~FXPresetRecallComponent() {
  if (observesEffect_) {
    loaded.removeObserver(this);
    type.removeObserver(this);
  }
  if (auto *cache = services.lookupCache(category))
    cache->delegates.remove(this);
}
} // namespace Presonus::Panel
