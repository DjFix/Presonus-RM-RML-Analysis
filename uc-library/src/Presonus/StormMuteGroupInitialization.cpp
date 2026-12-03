#include "presonus/AllMutesGroup.hpp"
#include "presonus/FileMuteGroup.hpp"
#include "presonus/StormMuteGroupComponent.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <stdexcept>

namespace Presonus {
void StormMuteGroupComponent::init() {
  if (!lifecycle)
    throw std::logic_error("init requires explicit owned lifecycle");
  if (!state.mixer || !state.muteData)
    throw std::logic_error(
        "init requires actual mixer and mute parameter data");
  // A borrowed preinitialized projection cannot be merged with native append
  // storage without inventing ownership/history. Reject before mutation.
  if (nativeGroups.isEmpty() && (!state.groups.isEmpty() || state.allGroup))
    throw std::logic_error("init requires an initially empty group projection");
  auto append = [&](std::unique_ptr<MuteGroupBase> object, bool all) {
    object->portableBindMixerData(*state.muteData);
    auto adapter = std::make_unique<presonus::storm_mute_port::Group>(*object);
    adapter->file = !all;
    adapter->all = all;
    auto *result = adapter.get();
    // Ownership is retained if provider vector growth fails. Native drops an
    // uninserted pointer; this port never intentionally leaks an allocation.
    ownedGroups.push_back(std::move(object));
    ownedAdapters.push_back(std::move(adapter));
    nativeGroups.add(result); // Native continues when insertion fails.
    return result;
  };
  for (unsigned int i = 0; i < 8; ++i) {
    auto timer = std::make_unique<DelayTimer>(1.f);
    auto *timerPointer = timer.get();
    ownedTimers.push_back(std::move(timer));
    state.storeTimers.add({timerPointer, nullptr}); // Failure does not abort.
    auto filename = getFileName(i);
    const unsigned int tag =
        i == static_cast<unsigned int>(nativeGroups.count() - 1) ? 0 : i + 2;
    auto *parameter = getParameterByTag(tag);
    if (!parameter)
      throw std::logic_error(
          "FileMuteGroup requires its actual switch parameter");
    auto *group = append(
        std::make_unique<FileMuteGroup>(filename, parameter, *state.mixer),
        false);
    if (nativeGroups.contains(group) && state.groups.count() < 8)
      state.groups.add(group);
    if (auto *name = getParameterByTag(i + 10))
      name->fromString(createDefaultName(i), false);
  }
  state.allGroup = append(std::make_unique<AllMutesGroup>(*state.mixer), true);
  for (int i = 0; i < state.muteData->allMutes.count(); ++i) {
    auto *parameter = state.muteData->allMutes[i];
    // cleanup uses the same authoritative identities; duplicates are native
    // repeat observations, with provider observer deduplication left intact.
    if (!state.cleanupParameters.add(parameter))
      throw std::bad_alloc();
    parameter->addObserver(this);
    if (!state.mixerMutes.contains(parameter) &&
        !state.mixerMutes.add(parameter))
      throw std::bad_alloc();
  }
  for (int i = 0; i < state.groups.count(); ++i) {
    auto &group = state.groups[i]->state;
    group.status = getParameterByTag(i + 19);
    group.active = getParameterByTag(i + 2);
  }
  state.allGroup->state.status = getParameterByTag(18);
  state.allGroup->state.active = getParameterByTag(0);
}
} // namespace Presonus
