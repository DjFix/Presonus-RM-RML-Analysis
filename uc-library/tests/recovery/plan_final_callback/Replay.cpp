#include "presonus/LcdView.hpp"
#include <array>
#include <cstdio>
struct Observer final : Presonus::ILcdViewObserver {
  std::array<unsigned, 32> state{};
  void onFocusControlChanged(Core::Portable::Control *) override { ++state[0]; }
};
extern "C" __attribute__((noinline)) void
exact_default_callback(Presonus::ILcdViewObserver &observer,
                       const Presonus::LcdView &view) {
  observer.Presonus::ILcdViewObserver::onDestroyed(view);
}
int main() {
  Observer observer;
  for (unsigned seed = 0; seed != 32; ++seed) {
    observer.state.fill(seed);
    const auto before = observer.state;
    {
      Presonus::LcdView view(Core::Rect(0, 0, 1, 1), Core::kBitmapRGBAlpha,
                             Core::Portable::RootView::kOffscreenMode);
      exact_default_callback(observer, view);
      if (observer.state != before)
        return 1;
      view.bindObserver(&observer);
    }
    if (observer.state != before)
      return 2;
  }
  std::puts("32 qualified default callbacks and 32 actual LcdView destruction "
            "callbacks passed");
}
