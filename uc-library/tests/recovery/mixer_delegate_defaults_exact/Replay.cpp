#include "presonus/mixer/MixerComponentBaseDelegate.hpp"
#include <array>
#include <cstring>
#include <iostream>
#include <type_traits>

using Base = Presonus::Mixer::MixerComponentBase::Delegate;
// These overrides only satisfy the other interface slots. The two targets
// remain inherited base defaults and are called explicitly through their base
// scope.
struct Observer final : Base {
  std::array<unsigned char, 32> marker{};
  void clientsChanged() override {}
  void notifyStoring(bool) override {}
  void faderLocateDirty(Presonus::Mixer::ChannelComponent *) override {}
};
extern "C" __attribute__((noinline)) void invoke_link(Base *p) {
  p->Base::linkChanged();
}
extern "C" __attribute__((noinline)) void invoke_selection(Base *p) {
  p->Base::selectionChanged();
}
// Check the selected portable declaration, without claiming native return type.
static_assert(
    std::is_same_v<decltype(std::declval<Base &>().linkChanged()), void>);
static_assert(
    std::is_same_v<decltype(std::declval<Base &>().selectionChanged()), void>);
int main() {
  for (const auto seed : {0x35, 0xa5}) {
    for (const auto method : {0, 1}) {
      Observer observer;
      observer.marker.fill(static_cast<unsigned char>(seed));
      std::array<unsigned char, sizeof(observer)> before{};
      std::memcpy(before.data(), &observer, before.size());
      if (method == 0)
        invoke_link(&observer);
      else
        invoke_selection(&observer);
      if (std::memcmp(before.data(), &observer, before.size()) != 0)
        return 2;
      std::cout << method << ' ' << seed << " unchanged\n";
    }
  }
}
