#pragma once
#include "core/portable/corecomponent.h"
#include "core/public/corevector.h"
#include "presonus/DspComponent.hpp"
#include "presonus/mixer/DelayComponent.hpp"
#include <array>
#include <cstdint>

namespace presonus::mixer_fx {
// Independent source-port boundary for app-specific providers not recovered
// here. No original inheritance, object layout, ownership or provider ABI is
// asserted.
struct AppBoundary {
  virtual ~AppBoundary() = default;
  virtual void setControllerDirty() = 0;
  virtual std::uint32_t getTypeNumber() = 0;
  virtual void updateTypeName() = 0;
  virtual void handleTypeChange(bool edit) = 0;
};
struct LoadState {
  Presonus::DspComponent &dsp;
  Core::Portable::Parameter &diagnostic0, &diagnostic1, &diagnostic2;
  bool loading = false;
};
struct InterpolatorState {
  std::array<Core::Portable::Parameter *, 6> parameters{};
  Core::Vector<Core::Portable::Parameter *> deferred;
};
struct State {
  Core::Portable::Component &parameterOwner;
  Core::Portable::Parameter &typeParameter;
  Core::Portable::Parameter &recalledTypeParameter;
  AppBoundary &app;
  bool dirty = false;
  bool recalledTypePending = false;
  LoadState *load = nullptr; // required borrowed binding for load only
  Core::Portable::Parameter *displayedTypeParameter = nullptr;
  InterpolatorState *interpolation = nullptr;
  // Borrowed DSP for synchronization when no load binding is available.
  Presonus::DspComponent *syncDsp = nullptr;
};
} // namespace presonus::mixer_fx

namespace Presonus::Mixer {
// Portable source port with original encoded method identities. State is an
// explicit adaptation; original return declarations and class layout
// unresolved.
// Intentional real CCL base/type-query adaptation; original RTTI is recorded
// separately. Existing borrowed application bindings remain authoritative.
class FXComponent : public Core::Portable::Component {
public:
  DECLARE_CORE_CLASS(0x16fd2c, FXComponent, Core::Portable::Component)
  explicit FXComponent(presonus::mixer_fx::State &state) : state_(state) {}
  // Independent source-port state accessor, no original method identity.
  presonus::mixer_fx::State &sourcePortState() { return state_; }
  // Identity conversion observed in ARM; original static return is unresolved.
  virtual std::int32_t getEffectTypeInternal(Presonus::EffectType type);
  // Provisional signed integer return; ordinary mangling omits it.
  std::int32_t getTypeNum() const;
  // Native dispatch accepts negative parameters for valid effect types.
  // The portable bool return is provisional.
  bool isValidParamForType(Presonus::EffectType type, int parameter);
  void setFxDirty();
  void updateFxTypeName();
  void setInterpolator(int parameterIndex, int effectType);
  // The source port has no result; the original declaration is unresolved.
  void syncFxValues();
  bool recallFxType();
  bool isChildParameter(const Core::Portable::Parameter &parameter) const;
  bool refreshFx(bool edit);
  // Real CCL base constrains this source-port return to bool.
  bool load(const Core::Portable::InputStorage &) override;

  // Portable no-effect hook; original return declaration is unresolved.
  virtual void tap();
  // Original result bits are all ones; signed return remains provisional.
  virtual int mapIDs(int selector);
  virtual Core::Portable::ParamValue
  mapValues(Core::Portable::Parameter *parameter);

private:
  presonus::mixer_fx::State &state_;
};
} // namespace Presonus::Mixer
