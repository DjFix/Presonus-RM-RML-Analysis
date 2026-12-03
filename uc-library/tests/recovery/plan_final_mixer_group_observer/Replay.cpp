#include "presonus/mixer/AutoFilterGroupManager.hpp"
#include "presonus/mixer/ChannelComponent.hpp"
#include "presonus/mixer/GroupChangeObserver.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <cassert>
#include <cstdlib>
static void *watched;
static unsigned removes, frees;
static Core::Portable::Parameter *source;
extern "C" void
realRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__real__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void
wrapRemove(Core::Portable::Parameter *, Core::Portable::IParamObserver *) asm(
    "__wrap__ZN4Core8Portable9Parameter14removeObserverEPNS0_"
    "14IParamObserverE");
extern "C" void wrapRemove(Core::Portable::Parameter *p,
                           Core::Portable::IParamObserver *o) {
  if (p == source)
    ++removes;
  realRemove(p, o);
}
void operator delete(void *p) noexcept {
  if (p == watched) {
    assert(removes == 1);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void d0(Presonus::Mixer::GroupChangeObserver *) asm(
    "_ZN8Presonus5Mixer19GroupChangeObserverD0Ev");
extern "C" void d1(Presonus::Mixer::GroupChangeObserver *) asm(
    "_ZN8Presonus5Mixer19GroupChangeObserverD1Ev");
extern "C" void d2(Presonus::Mixer::GroupChangeObserver *) asm(
    "_ZN8Presonus5Mixer19GroupChangeObserverD2Ev");
int main() {
  Presonus::Mixer::ChannelComponent channel(
      Presonus::Mixer::ChannelComponent::SourcePortConstruction{});
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.tag = 25;
  info.maxValue = 1.f;
  channel.addParameters(&info, 1);
  source = channel.getParameterByTag(25);
  for (auto destroy : {d0, d1, d2}) {
    Presonus::Mixer::AutoFilterGroupManager manager(
        Presonus::Mixer::AutoFilterGroupManager::SourcePortConstruction{});
    auto *p = new Presonus::Mixer::GroupChangeObserver(&channel, manager);
    watched = p;
    removes = frees = 0;
    destroy(p);
    assert(removes == 1 && frees == unsigned(destroy == d0));
    if (destroy != d0)
      ::operator delete(p);
    assert(frees == 1);
    watched = nullptr;
    source->setValue(source->getValue() == 0.f ? 1.f : 0.f, true);
    assert(manager.portableUpdateChannels().count() == 0);
  }
  {
    Core::Vector<Presonus::Mixer::ChannelComponent *> channels;
    channels.add(&channel);
    Presonus::Mixer::MixerComponentBase mixer;
    mixer.sipSoloChannels = &channels;
    {
      Presonus::Mixer::AutoFilterGroupManager manager("owned-route", mixer);
      assert(manager.portableOwnedComponents().count() == 1);
      watched = manager.portableOwnedComponents().at(0);
      removes = frees = 0;
    }
    assert(removes == 1 && frees == 1);
    watched = nullptr;
    source->setValue(0.5f, true);
  }
  source = nullptr;
}
