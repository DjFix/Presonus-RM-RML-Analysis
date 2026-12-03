#pragma once
// Independent owning resource composition. Original hierarchy/layout and
// complete constructor behavior remain unresolved; this is not an original ARM
// ABI class.
#include "presonus/StormMixSceneComponent.hpp"
#include "presonus/StormMuteGroupComponent.hpp"
#include "presonus/avb/AvbComponent.hpp"
#include "presonus/mixer/MixerComponent.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
#include <cstring>
#include <memory>
#include <stdexcept>
namespace presonus::mixer_component_port {
class OwnedMixerResources {
public:
  OwnedMixerResources(
      std::unique_ptr<Presonus::Mixer::MixerComponentBase> model,
      std::unique_ptr<MixerState> state,
      std::unique_ptr<Presonus::UC::ServerImplementation> implementation,
      std::unique_ptr<Presonus::StormMuteGroupComponent> muteGroups,
      std::unique_ptr<Presonus::StormMixSceneComponent> mixScenes)
      : model_(std::move(model)), heldMute_(std::move(muteGroups)),
        heldScenes_(std::move(mixScenes)),
        root_(std::make_unique<Presonus::UC::ServerRootComponent>(
            Presonus::UC::ServerRootComponent::SourcePortOwnedImplementation{},
            "", std::move(implementation))),
        state_(std::move(state)),
        baseSnapshot_(std::make_unique<Core::Portable::Attributes>(
            Core::Portable::AttributeAllocator::getDefault())) {
    // Existing borrowed state/providers are never silently adopted. The caller
    // must supply actual custom providers, with their borrowed dependencies
    // alive through root destruction. No placeholder custom component is made.
    if (!model_ || !state_ || !heldMute_ || !heldScenes_ ||
        state_->channels.count() != 0)
      throw std::invalid_argument(
          "owning mixer requires empty channel roster and real providers");
    if (model_->childLookupParameters || model_->sipMuteSnapshot)
      throw std::invalid_argument(
          "owned root conflicts with borrowed child graph");
    model_->childLookupParameters = root_.get();
    model_->sipMuteSnapshot = baseSnapshot_.get();
    auto *muteObserver =
        static_cast<Core::Portable::IParamObserver *>(heldMute_.get());
    for (const char *name : {"aux", "fxbus", "sub", "main", "mono", "fx",
                             "line", "return", "fxreturn", "talkback", "geq"})
      attach(*root_, std::make_unique<Presonus::UC::ServerComponent>(name));
    heldMute_->setName("mutegroup");
    heldScenes_->setName("mixscene");
    attach(*root_, std::move(heldMute_));
    attach(*root_, std::move(heldScenes_));
    if (model_->sceneSettings)
      if (auto *parameter = model_->sceneSettings->getParameterByTag(5))
        registration_.bind(*parameter, *muteObserver);
  }
  ~OwnedMixerResources() {
    // Mirrors only the bounded resource-layer ordering: actual panic/state
    // storage precedes the reused ServerRoot ownership adapter. The model stays
    // alive for custom root-child callbacks. Typed alias vectors use the
    // explicit source-port aggregate, not the original twelve-field layout;
    // settings observers follow the verified original tag-5 registration.
    state_.reset();
    registration_.clear();
    baseSnapshot_.reset();
    model_->sipMuteSnapshot = nullptr;
    // These are nonowning alias rosters. Release storage, never child pointers.
    model_->delegates.resize(0);
    model_->delegates.setCount(0);
    model_->inputChannels.resize(0);
    model_->inputChannels.setCount(0);
    model_->mixChannels.resize(0);
    model_->mixChannels.setCount(0);
    root_.reset();
    model_->childLookupParameters = nullptr;
    model_.reset();
  }
  bool addChannel(const char *groupName,
                  std::unique_ptr<Presonus::Mixer::ChannelComponent> channel) {
    auto *group = root_->findChild(groupName);
    if (!group || !channel || channel->getParent())
      throw std::invalid_argument("invalid owning channel insertion");
    auto *pointer = channel.get();
    attach(*group, std::move(channel));
    // The native caller continues after the alias-vector boundary regardless
    // of its return word. A roster allocation failure must not undo the actual
    // Core parent's ownership or fabricate a child delete.
    try {
      return state_->channels.add(pointer);
    } catch (const std::bad_alloc &) {
      return false;
    }
  }
  void addAvb(std::unique_ptr<Presonus::AVB::AvbComponent> avb) {
    if (!avb || root_->findChild("avb"))
      throw std::invalid_argument("invalid or duplicate AVB owner");
    auto *observer = static_cast<Core::Portable::IParamObserver *>(avb.get());
    avb->setName("avb");
    attach(*root_, std::move(avb));
    registration_.bindAvb(*observer);
  }
  Presonus::UC::ServerRootComponent &root() { return *root_; }
  MixerState &state() { return *state_; }
  Presonus::Mixer::MixerComponentBase &model() { return *model_; }

private:
  static void attach(Core::Portable::Component &parent,
                     std::unique_ptr<Core::Portable::Component> child) {
    if (!child || child->getParent())
      throw std::invalid_argument("child already has an owner");
    auto *pointer = child.get();
    // Pinned CCL sets parent before trying vector insertion. Retain the unique
    // owner until membership is observed. On allocation failure its destructor
    // remains responsible for the unretained child; no duplicate roster owns
    // it.
    parent.addChild(pointer);
    bool retained = false;
    for (int i = 0; i < parent.countChildren(); ++i)
      retained |= parent.getChild(i) == pointer;
    if (!retained)
      throw std::bad_alloc();
    child.release();
  }
  struct SettingsRegistration {
    Core::Portable::Parameter *parameter = nullptr;
    Core::Portable::IParamObserver *mute = nullptr, *avb = nullptr;
    // Bound provider must outlive the root; owned settings children already do.
    // Set handles before registration so constructor unwind can safely detach
    // even if the actual provider allocation throws before retaining an entry.
    void bind(Core::Portable::Parameter &p, Core::Portable::IParamObserver &m) {
      parameter = &p;
      mute = &m;
      parameter->addObserver(mute);
    }
    void bindAvb(Core::Portable::IParamObserver &a) {
      if (parameter) {
        avb = &a;
        parameter->addObserver(avb);
      }
    }
    void clear() {
      if (parameter) {
        if (mute)
          parameter->removeObserver(mute);
        if (avb)
          parameter->removeObserver(avb);
      }
      parameter = nullptr;
      mute = avb = nullptr;
    }
    ~SettingsRegistration() { clear(); }
  };
  std::unique_ptr<Presonus::Mixer::MixerComponentBase> model_;
  // Hold custom arguments as members before root construction so exception
  // cleanup destroys every custom provider before its borrowed model.
  std::unique_ptr<Presonus::StormMuteGroupComponent> heldMute_;
  std::unique_ptr<Presonus::StormMixSceneComponent> heldScenes_;
  std::unique_ptr<Presonus::UC::ServerRootComponent> root_;
  std::unique_ptr<MixerState> state_;
  std::unique_ptr<Core::Portable::Attributes> baseSnapshot_;
  SettingsRegistration registration_;
};
} // namespace presonus::mixer_component_port
