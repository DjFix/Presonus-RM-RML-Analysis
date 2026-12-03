#include "presonus/mixer/NetworkSelectComponent.hpp"
#include "presonus/network/WIFIManager.hpp"
#include <cassert>
#include <cstdlib>
using Presonus::WIFIManager;
struct Environment final : presonus::network::WiFiEnvironment {
  int command(const char *) override { std::abort(); }
  bool exists(const char *) override { std::abort(); }
  void remove(const char *) override { std::abort(); }
  bool read(const char *, std::string &) override { std::abort(); }
  bool write(const char *, const std::string &) override { std::abort(); }
  bool pipe(const char *, std::string &) override { std::abort(); }
  void sleep(unsigned) override { std::abort(); }
  long long milliseconds() override { return 0; }
  std::string tempDirectory() override { return "."; }
  std::vector<std::pair<std::string, std::string>> addresses() override {
    std::abort();
  }
};
struct Services final : presonus::network_select::NetworkServices {
  void serverNotify(const Presonus::UC::MessageAttributes &) override {
    std::abort();
  }
  void scan(bool) override { std::abort(); }
  void idle() override { std::abort(); }
  void join(const char *, const char *) override { std::abort(); }
  void updateList(Core::Portable::ListParam *, Core::Portable::ListParam *,
                  Core::Portable::ListParam *, bool) override {
    std::abort();
  }
  void suspendAdaptors(bool) override { std::abort(); }
  void configureInterface(const char *) override { std::abort(); }
  const char *managerName(const WIFIManager &) const override { std::abort(); }
  const char *managerSSID(const WIFIManager &) const override { std::abort(); }
  const char *managerIP(const WIFIManager &, int) override { std::abort(); }
  const void *find(const char *) override { std::abort(); }
  bool hasFlag(const void *, const char *) override { std::abort(); }
  const char *signalText(const void *) const override { std::abort(); }
};
static Presonus::DelayTimer *timers[2];
static WIFIManager *manager;
static void *parent;
static unsigned constructed, destroyed, removed, freed, children;
static bool capture;
extern "C" void realTimer(Presonus::DelayTimer *,
                          float) asm("__real__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *,
                          float) asm("__wrap__ZN8Presonus10DelayTimerC1Ef");
extern "C" void wrapTimer(Presonus::DelayTimer *p, float value) {
  if (capture) {
    assert(value == 10.f && constructed < 2);
    timers[constructed++] = p;
  }
  realTimer(p, value);
}
extern "C" void
realTimerD1(Presonus::DelayTimer *) asm("__real__ZN8Presonus10DelayTimerD1Ev");
extern "C" void
wrapTimerD1(Presonus::DelayTimer *) asm("__wrap__ZN8Presonus10DelayTimerD1Ev");
extern "C" void wrapTimerD1(Presonus::DelayTimer *p) {
  if (p == timers[0] || p == timers[1]) {
    assert(removed == 1 && destroyed < 2 && p == timers[1 - destroyed]);
    ++destroyed;
  }
  realTimerD1(p);
}
extern "C" void realRemove(WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__real__ZN8Presonus11WIFIManager14removeDelegateEPNS_"
    "19WIFIManagerDelegateE");
extern "C" void wrapRemove(WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__wrap__ZN8Presonus11WIFIManager14removeDelegateEPNS_"
    "19WIFIManagerDelegateE");
extern "C" void wrapRemove(WIFIManager *p, Presonus::WIFIManagerDelegate *d) {
  assert(p == manager && destroyed == 0 && p->delegateCount() == 1);
  realRemove(p, d);
  assert(p->delegateCount() == 0);
  ++removed;
}
void operator delete(void *p) noexcept {
  if (p == parent) {
    assert(destroyed == 2 && removed == 1 && children == 3);
    ++freed;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override {
    assert(destroyed == 2 && removed == 1);
    ++::children;
  }
};
extern "C" void d0(Presonus::Mixer::NetworkSelectComponent *) asm(
    "_ZN8Presonus5Mixer22NetworkSelectComponentD0Ev");
extern "C" void d1(Presonus::Mixer::NetworkSelectComponent *) asm(
    "_ZN8Presonus5Mixer22NetworkSelectComponentD1Ev");
extern "C" void d2(Presonus::Mixer::NetworkSelectComponent *) asm(
    "_ZN8Presonus5Mixer22NetworkSelectComponentD2Ev");
int main() {
  Environment environment;
  presonus::network::setWiFiEnvironmentForTesting(&environment);
  Services services;
  WIFIManager provider;
  manager = &provider;
  for (auto destroy : {d0, d1, d2}) {
    constructed = destroyed = removed = freed = children = 0;
    capture = true;
    auto *p = new Presonus::Mixer::NetworkSelectComponent(
        presonus::network_select::OwnedLifecycle{}, services, provider);
    capture = false;
    parent = p;
    assert(constructed == 2 && provider.delegateCount() == 1);
    for (unsigned n = 0; n < 3; ++n)
      p->addChild(new Child);
    destroy(p);
    assert(destroyed == 2 && removed == 1 && freed == unsigned(destroy == d0));
    if (destroy != d0)
      ::operator delete(p);
    assert(freed == 1);
    parent = nullptr;
    timers[0] = timers[1] = nullptr;
  }
  manager = nullptr;
}
