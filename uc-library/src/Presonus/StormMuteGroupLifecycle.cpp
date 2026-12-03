#include "presonus/StormMuteGroupComponent.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
namespace Presonus {
namespace {
// Original on_off is SHT_NOBITS; runtime initialization remains unresolved.
// Preserve numeric ListParam behavior without inventing display strings.
const char *onOff[2] = {nullptr, nullptr};
const Core::Portable::ParamInfo muteParameters[] = {
    {2, 0, "allon", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 2, nullptr, nullptr, onOff,
     "All On", nullptr},
    {2, 1, "alloff", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr, onOff,
     "All Off", nullptr},
    {2, 2, "mutegroup1", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 1", nullptr},
    {2, 3, "mutegroup2", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 2", nullptr},
    {2, 4, "mutegroup3", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 3", nullptr},
    {2, 5, "mutegroup4", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 4", nullptr},
    {2, 6, "mutegroup5", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 5", nullptr},
    {2, 7, "mutegroup6", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 6", nullptr},
    {2, 8, "mutegroup7", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 7", nullptr},
    {2, 9, "mutegroup8", 0.0f, 1.0f, 0.0f, 0.0f, 1.0f, 0, nullptr, nullptr,
     onOff, "Mute Group 8", nullptr},
    {4, 10, "mutegroup1username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 1 Name", nullptr},
    {4, 11, "mutegroup2username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 2 Name", nullptr},
    {4, 12, "mutegroup3username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 3 Name", nullptr},
    {4, 13, "mutegroup4username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 4 Name", nullptr},
    {4, 14, "mutegroup5username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 5 Name", nullptr},
    {4, 15, "mutegroup6username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 6 Name", nullptr},
    {4, 16, "mutegroup7username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 7 Name", nullptr},
    {4, 17, "mutegroup8username", 0.0f, 0.0f, 0.0f, 0.0f, 0.0f, 2, nullptr,
     nullptr, nullptr, "Mute Group 8 Name", nullptr},
    {1, 18, "allon_status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "", nullptr,
     "All On status", nullptr},
    {1, 19, "mutegroup1status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 1 status", nullptr},
    {1, 20, "mutegroup2status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 2 status", nullptr},
    {1, 21, "mutegroup3status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 3 status", nullptr},
    {1, 22, "mutegroup4status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 4 status", nullptr},
    {1, 23, "mutegroup5status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 5 status", nullptr},
    {1, 24, "mutegroup6status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 6 status", nullptr},
    {1, 25, "mutegroup7status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 7 status", nullptr},
    {1, 26, "mutegroup8status", -1.0f, 0.0f, 0.0f, -1.0f, 1.0f, 16, "", "",
     nullptr, "Mute Group 8 status", nullptr}};
} // namespace
StormMuteGroupComponent::StormMuteGroupComponent(
    const char *name, Mixer::MixerComponentBase &mixer,
    presonus::mute_group_port::MixerData &muteData,
    presonus::storm_mute_port::Services &services,
    presonus::storm_mute_port::OwnedLifecycleTag)
    : UC::ServerComponent(name),
      lifecycle(std::make_unique<LifecycleState>(services)),
      state(lifecycle->state) {
  state.mixer = &mixer;
  state.muteData = &muteData;
  state.enabled = false;
  state.recalling = false;
  state.actionTimer.production = &lifecycle->action;
  state.releaseTimer.production = &lifecycle->release;
  addParameters(muteParameters, 27, false);
}
} // namespace Presonus
