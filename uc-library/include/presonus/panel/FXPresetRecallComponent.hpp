#pragma once
#include "core/portable/corecomponent.h"
#include "core/portable/corefilename.h"

namespace Presonus::Mixer {
class FXComponent;
class MixerComponent;
} // namespace Presonus::Mixer
namespace Presonus::Panel {
class PresetNameCache;
}
namespace presonus::fx_preset_recall_port {
// Independent source-port boundary. This does not establish the original
// manager ABI. Implementations must bind the application preset manager;
// test doubles only validate this caller boundary.
struct FxRecallCache {
  Core::Vector<void *> delegates;
};
struct FxRecallServices {
  virtual ~FxRecallServices() = default;
  virtual Core::Portable::FileName presetPath(unsigned int slot,
                                              const char *category) = 0;
  virtual void presetInfo(char *name, int capacity, unsigned int slot,
                          const char *category) = 0;
  virtual FxRecallCache *lookupCache(const char *category) = 0;
  // Source-port lifetime boundary: remove the real callback registration before
  // the child enters provider/base teardown. Services must outlive the child.
  virtual void detachCacheObserver(const char *category, void *child) {
    if (auto *cache = lookupCache(category))
      cache->delegates.remove(child);
  }
};
} // namespace presonus::fx_preset_recall_port
namespace Presonus::Panel {
// Portable source port. Field layout and inheritance are selected for actual
// CCL integration; no original ARM object layout is asserted.
class FXPresetRecallComponent : public Core::Portable::Component {
public:
  struct SourcePortConstruction {};
  FXPresetRecallComponent(SourcePortConstruction,
                          presonus::fx_preset_recall_port::FxRecallServices &,
                          const char *, const char *, int, Mixer::FXComponent &,
                          Mixer::MixerComponent &);
  ~FXPresetRecallComponent() override;
  FXPresetRecallComponent(
      presonus::fx_preset_recall_port::FxRecallServices &services,
      Core::Portable::Parameter &slot, Core::Portable::Parameter &loaded,
      Core::Portable::Parameter &typeName,
      Core::Portable::Parameter &presetName, Core::Portable::Parameter &type,
      const char *category, int effectSlot);
  const char *sourcePortCategory() const { return category.str(); }
  void onIdle() override;
  int getSlotNum() const;
  // The default whole-cache observer has no application effects.
  virtual void cacheUpdated(PresetNameCache &);
  void cacheUpdated(PresetNameCache &, int, const char *, const char *);
  bool isSlotEmpty(unsigned int) const;
  bool isChildParameter(const Core::Portable::Parameter &) const;
  void paramChanged(Core::Portable::Parameter *, int) override;
  bool getFileName(unsigned int, Core::Portable::FileName &) const;
  void getFxName(Core::Portable::Parameter &, unsigned int) const;
  void init();
  // The caller retains the live roster and its effects for this component.
  void
  sourcePortBindEffects(const Core::Vector<Mixer::FXComponent *> &effects) {
    effectRoster = &effects;
  }
  // The portable bool represents native result words 0 and 1.
  bool recallFxPreset();
  // Native preconditions: finite int-convertible values; loaded type index in
  // the selected nine-entry reverb or four-entry delay table.
  void updateFxName();

private:
  Core::Portable::Parameter &createParameter(int);
  bool observesEffect_ = false;
  presonus::fx_preset_recall_port::FxRecallServices &services;
  Core::Portable::Parameter &slot, &loaded, &typeName, &presetName, &type;
  Core::CString64 category;
  int effectSlot;
  const Core::Vector<Mixer::FXComponent *> *effectRoster = nullptr;
};
} // namespace Presonus::Panel
