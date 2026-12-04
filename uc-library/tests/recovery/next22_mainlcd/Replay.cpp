#ifdef NDEBUG
#error "MainLCD lifecycle replay requires C++ assertions"
#endif
#include "core/portable/gui/corecontrols.h"
#include "presonus/MainLCDComponent.hpp"
#include "presonus/PageComponent.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <new>
using LCD = Presonus::MainLCDComponent;
extern "C" void exactD0(LCD *) asm("_ZN8Presonus16MainLCDComponentD0Ev");
extern "C" void exactD1(LCD *) asm("_ZN8Presonus16MainLCDComponentD1Ev");
static void *target;
static Presonus::LcdView *activeLcd;
static int frees, baseEntries, childDestroyed, focusCalls;
static presonus::mainlcd_port::State *currentState;
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p == target)
    ++frees;
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  if (p == target)
    ++frees;
  __real__ZdlPvm(p, n);
}
extern "C" void
__real__ZN4Core8Portable9ComponentD2Ev(Core::Portable::Component *);
extern "C" void
__wrap__ZN4Core8Portable9ComponentD2Ev(Core::Portable::Component *p) {
  if (p == target) {
    ++baseEntries;
    if (activeLcd)
      assert(!activeLcd->hasObserver());
    if (currentState)
      assert(currentState->current == nullptr &&
             currentState->pages.isEmpty() && currentState->views.isEmpty());
  }
  __real__ZN4Core8Portable9ComponentD2Ev(p);
}
struct App final : presonus::mainlcd_port::Application {
  int binds = 0;
  Presonus::PageComponent *findPage(int) const override { std::abort(); }
  void requestPage(Presonus::PageComponent *) override { std::abort(); }
  void showNextPage() override { std::abort(); }
  int startPageTag() const override { return 0; }
  Core::Portable::RootView *rootView(Presonus::LcdView *v) const override {
    return v;
  }
  void observeView(Presonus::LcdView *, LCD &) override { ++binds; }
};
struct Derived final : LCD {
  using LCD::LCD;
  void onFocusControlChanged(Core::Portable::Control *) override {
    ++focusCalls;
  }
};
struct Child final : Core::Portable::Component {
  ~Child() override { ++childDestroyed; }
};
struct Foreign final : Presonus::ILcdViewObserver {
  int destroyed = 0, detached = 0;
  void onFocusControlChanged(Core::Portable::Control *) override {}
  void onDestroyed(const Presonus::LcdView &) override { ++destroyed; }
  void onObserverDetached(const Presonus::LcdView &) override { ++detached; }
};
static Presonus::LcdView *view() {
  return new Presonus::LcdView(Core::Rect(0, 0, 8, 8), Core::kBitmapRGBAlpha,
                               Core::Portable::RootView::kOffscreenMode);
}
int main() {
  int cases = 0;
  for (int variant = 0; variant < 3; ++variant)
    for (bool linked : {false, true})
      for (bool nonempty : {false, true}) {
        App app;
        presonus::mainlcd_port::State state;
        Presonus::PageComponent page("borrowed", "", 3);
        Core::Portable::View borrowed;
        void *storage =
            ::operator new(variant == 2 ? sizeof(Derived) : sizeof(LCD));
        LCD *object =
            variant == 2 ? static_cast<LCD *>(new (storage) Derived(app, state))
                         : new (storage) LCD(app, state);
        auto *lcd = view();
        if (linked)
          object->setLcdView(lcd);
        if (nonempty) {
          state.pages.add(&page);
          state.views.add(&borrowed);
          state.current = &page;
        }
        object->addChild(new Child);
        target = object;
        activeLcd = lcd;
        currentState = &state;
        frees = baseEntries = childDestroyed = 0;
        if (variant == 0)
          exactD0(object);
        else if (variant == 1)
          exactD1(object);
        else
          static_cast<Derived *>(object)->~Derived();
        assert(baseEntries == 1 && childDestroyed == 1 &&
               frees == (variant == 0));
        assert(state.current == nullptr && state.pages.isEmpty() &&
               state.views.isEmpty());
        target = nullptr;
        activeLcd = nullptr;
        currentState = nullptr;
        if (variant != 0)
          ::operator delete(storage);
        // Actual live view destruction must never call back into ended
        // component.
        delete lcd;
        assert(page.getPageTag() == 3);
        ++cases;
      }
  // Owned State + actual view-first notification; public operation observes
  // cleared LCD.
  {
    App app;
    Derived object;
    object.bindApplication(app);
    auto *lcd = view();
    object.setLcdView(lcd);
    delete lcd;
    assert(!object.isEditingText());
    ++cases;
  }
  // Rebinding, repeated same binding, null binding and actual focus forwarding.
  {
    App app;
    presonus::mainlcd_port::State state;
    Derived object(app, state);
    auto *a = view();
    auto *b = view();
    Core::Portable::Control control;
    b->addView(&control);
    object.setLcdView(a);
    object.setLcdView(a);
    object.setLcdView(b);
    delete a;
    assert(state.lcd == b);
    focusCalls = 0;
    b->setFocusView(&control);
    assert(focusCalls == 1);
    object.setLcdView(nullptr);
    assert(state.lcd == nullptr);
    b->removeView(&control);
    delete b;
    assert(app.binds == 3);
    ++cases;
  }
  // Explicit portable replacement policy: relinquish cached view; preserve
  // foreign observer.
  {
    App app;
    presonus::mainlcd_port::State state;
    auto *object = new LCD(app, state);
    auto *lcd = view();
    Foreign foreign;
    object->setLcdView(lcd);
    lcd->bindObserver(&foreign);
    assert(state.lcd == nullptr);
    delete object;
    delete lcd;
    assert(foreign.destroyed == 1 && foreign.detached == 0);
    ++cases;
  }
  std::cout << "portable lifecycle cases=" << cases << "\n";
}
