#pragma once
#include "core/portable/corecomponent.h"
#include "core/portable/corefilename.h"
#include "core/public/corestringbuffer.h"
#include "presonus/delay_timer.hpp"
#include <array>
#include <cstdint>
#include <memory>

namespace Presonus {
class StormMixSceneComponent;
namespace Panel {
class PresetComponent;
class PresetNameManager;
} // namespace Panel
} // namespace Presonus
namespace presonus::scene_port {
// Independent source-port boundaries. These are not recovered original classes,
// delegate declarations, ownership rules or ARM object layouts.
struct StoreDelegate {
  virtual ~StoreDelegate() = default;
  virtual void enter(Presonus::StormMixSceneComponent &) = 0;
  virtual void leave(Presonus::StormMixSceneComponent &) = 0;
};
// Fixture-only timer service. Production uses borrowed real DelayTimer objects.
struct Timer {
  virtual ~Timer() = default;
  virtual bool executing() const = 0;
  virtual bool longEnough() const = 0;
  virtual void end() = 0;
};
// Explicit production ownership choice; distinct from borrowed configuration.
struct OwnedTimersTag {};
struct Recall {
  virtual ~Recall() = default;
  virtual bool recall(unsigned int index) const = 0;
};
} // namespace presonus::scene_port
namespace Presonus {
// Portable source binding to real CCL Component. Inheritance, member layout and
// unencoded return declarations are selected port contracts, not original ABI.
class StormMixSceneComponent : public Core::Portable::Component {
public:
  // Provisional source-port aggregate return and static pointer declaration.
  // Native string output is observed; original return/constness/ARM layout are
  // not established. The original constructor/lifecycle is outside this port.
  Core::CStringBuffer<32> createDefaultName(int index) const;
  static const char *kDefaultName;
  explicit StormMixSceneComponent(presonus::scene_port::Recall &recall)
      : recallBoundary(recall) {}
  StormMixSceneComponent(presonus::scene_port::Recall &,
                         presonus::scene_port::OwnedTimersTag);
  ~StormMixSceneComponent() override;
  class Delegate; // Original nested identity; declaration/layout unresolved.
  // Provisional void source-port return; original return declaration
  // unresolved.
  void init();
  // Provisional by-value FileName return: native aggregate output is observed,
  // but original return declaration, class layout and ARM ABI are unresolved.
  Core::Portable::FileName getFileName(unsigned int index) const;
  Core::Portable::FileName getUndoFileName() const;
  // Borrowed actual manager; nullptr selects the real CCL singleton.
  void configurePresetNames(Panel::PresetNameManager *value) {
    presetNames = value;
  }
  void setDelegate(Delegate *);
  void presetRecalled(const Panel::PresetComponent &, int);
  Delegate *sourcePortDelegate() const { return originalDelegate; }
  bool isStoreOn() const;
  void enterStoreState(bool state);
  void setAllMixButtons(bool state);
  void doRecall(unsigned int index);
  void onIdle() override;
  // Independent port configuration/accessors; no original identity claimed.
  void configureStoreDelegate(presonus::scene_port::StoreDelegate *value) {
    delegate = value;
  }
  // Borrowed objects and backing array must remain alive/stable during idle.
  void configureTimers(Presonus::DelayTimer **value, unsigned int count) {
    timers = value;
    fixtureTimers = nullptr;
    timerCount = count;
  }
  // Explicit fixture boundary; does not configure production timer objects.
  void configureFixtureTimers(presonus::scene_port::Timer **value,
                              unsigned int count) {
    fixtureTimers = value;
    timers = nullptr;
    timerCount = count;
  }
  std::uint32_t recalledIndex() const { return selectedIndex; }

private:
  // Native constructor establishes 17 distinct DelayTimer(1.0f) owners.
  // Storage is a source-port choice, not original vector/ARM layout.
  std::array<std::unique_ptr<Presonus::DelayTimer>, 17> ownedTimers_;
  std::array<Presonus::DelayTimer *, 17> ownedTimerViews_{};
  Panel::PresetNameManager *presetNames = nullptr;
  Delegate *originalDelegate =
      nullptr; // Borrowed; distinct from port delegate.
  presonus::scene_port::Recall &recallBoundary;
  presonus::scene_port::StoreDelegate *delegate = nullptr;
  Presonus::DelayTimer **timers = nullptr;
  presonus::scene_port::Timer **fixtureTimers = nullptr;
  unsigned int timerCount = 0;
  std::uint32_t selectedIndex = UINT32_MAX;
};
} // namespace Presonus
