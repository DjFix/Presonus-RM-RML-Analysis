#include "presonus/StormMixSceneComponent.hpp"
namespace Presonus {
StormMixSceneComponent::StormMixSceneComponent(
    presonus::scene_port::Recall &recall, presonus::scene_port::OwnedTimersTag)
    : recallBoundary(recall) {
  for (std::size_t i = 0; i < ownedTimers_.size(); ++i) {
    ownedTimers_[i] = std::make_unique<DelayTimer>(1.f);
    ownedTimerViews_[i] = ownedTimers_[i].get();
  }
  timers = ownedTimerViews_.data();
  timerCount = static_cast<unsigned int>(ownedTimerViews_.size());
}
StormMixSceneComponent::~StormMixSceneComponent() {
  // Original successful destruction deletes timer entries in forward order.
  // Borrowed configureTimers/configureFixtureTimers never transfer ownership.
  for (auto &timer : ownedTimers_)
    timer.reset();
}
} // namespace Presonus
