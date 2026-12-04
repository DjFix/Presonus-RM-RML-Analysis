#include "presonus/mixer/FXComponent.hpp"
#include "presonus/mixer/MixerComponent.hpp"
#include "presonus/panel/FxPresetComponent.hpp"
#include "presonus/panel/PresetNameCache.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include <algorithm>
#include <cstring>
#include <map>
#include <stdexcept>
#include <string>
#include <vector>
namespace Presonus::Panel {
struct FxPresetComponent::PersistenceState final
    : presonus::fx_preset_recall_port::FxRecallServices {
  struct CacheBinding final : PresetNameCache::Receiver {
    PresetNameCache &cache;
    FXPresetRecallComponent &child;
    unsigned char token = 0;
    PresetNameCache::Delegate *identity() {
      return reinterpret_cast<PresetNameCache::Delegate *>(&token);
    }
    CacheBinding(PresetNameCache &c, FXPresetRecallComponent &p)
        : cache(c), child(p) {
      cache.sourcePortBindReceiver(identity(), this);
      try {
        cache.addObserver(identity());
      } catch (...) {
        cache.sourcePortUnbindReceiver(identity());
        throw;
      }
    }
    ~CacheBinding() {
      cache.sourcePortRemoveObserver(identity());
      cache.sourcePortUnbindReceiver(identity());
    }
    void cacheChanged(PresetNameCache &c, int slot, const char *name,
                      const char *category) override {
      child.cacheUpdated(c, slot, name, category);
    }
    void cacheRebuilt(PresetNameCache &) override { child.updateFxName(); }
  };
  std::vector<std::unique_ptr<CacheBinding>> bindings;
  void observe(FXPresetRecallComponent &child) {
    if (auto *cache = manager.lookupCache(child.sourcePortCategory()))
      bindings.push_back(std::make_unique<CacheBinding>(*cache, child));
  }
  void detachCacheObserver(const char *category, void *child) override {
    // Match the native first-removal lifetime boundary using the concrete
    // receiver token owned by this adapter, not its synthetic delegate vector.
    for (auto it = bindings.begin(); it != bindings.end(); ++it)
      if (&(*it)->child == child) {
        bindings.erase(it);
        break;
      }
    FxRecallServices::detachCacheObserver(category, child);
  }
  PresetNameManager &manager;
  std::map<std::string, presonus::fx_preset_recall_port::FxRecallCache> caches;
  explicit PersistenceState(PresetNameManager &m) : manager(m) {}
  Core::Portable::FileName presetPath(unsigned slot,
                                      const char *category) override {
    if (auto *cache = manager.lookupCache(category))
      return cache->getFileNameForSlot(slot, true);
    return Core::Portable::FileName("");
  }
  void presetInfo(char *buffer, int capacity, unsigned slot,
                  const char *category) override {
    Core::CString64 name;
    Core::CString32 group;
    if (auto *cache = manager.lookupCache(category))
      cache->getPresetInfo(name, group, static_cast<int>(slot));
    Core::CString64 copy(name);
    if (capacity > 0) {
      const auto n = std::min<int>(copy.length(), capacity - 1);
      std::memcpy(buffer, copy.str(), n);
      buffer[n] = 0;
    }
  }
  presonus::fx_preset_recall_port::FxRecallCache *
  lookupCache(const char *category) override {
    return manager.lookupCache(category) ? &caches[category] : nullptr;
  }
};
void FxPresetComponent::bindPersistence(
    Presonus::Mixer::MixerComponent &mixer,
    Presonus::Mixer::MixerComponentBase &base,
    const Core::Vector<Presonus::Mixer::FXComponent *> &effects,
    PresetNameManager &manager) {
  if (persistence_)
    throw std::logic_error("FX persistence already bound");
  if (!preset || !ownedRecalls)
    throw std::logic_error(
        "FX persistence requires composed owning preset mode");
  for (int i = 0; i < effects.count(); ++i)
    if (!effects.at(i))
      throw std::invalid_argument(
          "FX effect collection must contain live effects");
  // FX callers use selector6, which has no Scene/settings dependency.
  // Do not reinitialize an existing SceneFilter or its cached controls.
  mixer_ = &mixer;
  mixerBase_ = &base;
  effects_ = &effects;
  manager_ = &manager;
  preset->sourcePortBindManager(manager);
  persistence_ = std::make_shared<PersistenceState>(manager);
}
void FxPresetComponent::init() {
  if (!preset || !ownedRecalls || !effects_ || !mixer_ || !persistence_)
    throw std::logic_error("FX init requires persistence binding");
  const int count = effects_->count();
  for (int index = 0; index < count; ++index) {
    const std::string name = "ch" + std::to_string(index + 1);
    auto child = std::make_unique<FXPresetRecallComponent>(
        FXPresetRecallComponent::SourcePortConstruction{}, *persistence_,
        name.c_str(), index <= 1 ? "reverb" : "delay", index,
        *effects_->at(index), *mixer_);
    auto *raw = child.get();
    preset->addChild(raw);
    child.release();
    if (ownedRecalls->add(raw))
      recalls = Core::ConstVector<FXPresetRecallComponent *>(
          ownedRecalls->getItems(), ownedRecalls->count());
    persistence_->observe(*raw);
    raw->sourcePortBindEffects(*effects_);
    raw->init();
    if (!currentChild)
      currentChild = raw;
  }
  preset->init();
}
} // namespace Presonus::Panel
