#include "presonus/PageComponent.hpp"
#include "presonus/network/WIFIManager.hpp"
#include "presonus/surface/NetworkSetupComponent.hpp"
#include "presonus/uc/NetworkClientManager.hpp"
#include "presonus/uc/NetworkItem.hpp"
#include <cassert>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <vector>
#ifdef NDEBUG
#error lifecycle replay requires assertions
#endif
using Core::Portable::Component;
using Presonus::Surface::NetworkSetupComponent;
using Presonus::UC::NetworkClientManager;
using Presonus::UC::NetworkItem;
namespace {
struct Event {
  int kind;
  void *pointer;
};
Event logEvents[4096];
int logCount = 0;
bool recording = false;
void *watched[8]{};
void record(int kind, void *pointer) {
  if (recording) {
    assert(logCount < 4096);
    logEvents[logCount++] = {kind, pointer};
  }
}
} // namespace
extern "C" void
callbackAcquired() asm("_ZN8Presonus7Surface21NetworkSetupComponent21onNetworkI"
                       "temAcquiredEPNS_2UC11NetworkItemE");
extern "C" void
callbackReleased() asm("_ZN8Presonus7Surface21NetworkSetupComponent21onNetworkI"
                       "temReleasedEPNS_2UC11NetworkItemE");
extern "C" void managerD0(NetworkClientManager *) asm(
    "_ZN8Presonus2UC20NetworkClientManagerD0Ev");
extern "C" void managerD1(NetworkClientManager *) asm(
    "_ZN8Presonus2UC20NetworkClientManagerD1Ev");
extern "C" void managerD2(NetworkClientManager *) asm(
    "_ZN8Presonus2UC20NetworkClientManagerD2Ev");
extern "C" void componentD0(NetworkSetupComponent *) asm(
    "_ZN8Presonus7Surface21NetworkSetupComponentD0Ev");
extern "C" void componentD1(NetworkSetupComponent *) asm(
    "_ZN8Presonus7Surface21NetworkSetupComponentD1Ev");
extern "C" void componentD2(NetworkSetupComponent *) asm(
    "_ZN8Presonus7Surface21NetworkSetupComponentD2Ev");
extern "C" void
subscribeEntry() asm("_ZN8Presonus2UC20NetworkClientManager9subscribeERN8preson"
                     "us2uc21NetworkAccessObserverE");
extern "C" void
unsubscribeEntry() asm("_ZN8Presonus2UC20NetworkClientManager11unsubscribeERN8p"
                       "resonus2uc21NetworkAccessObserverE");
extern "C" void __cyg_profile_func_enter(void *fn, void *) {
  if (fn == reinterpret_cast<void *>(&subscribeEntry))
    record(52, fn);
  if (fn == reinterpret_cast<void *>(&unsubscribeEntry))
    record(50, fn);
  if (fn == reinterpret_cast<void *>(&callbackAcquired))
    record(10, fn);
  if (fn == reinterpret_cast<void *>(&callbackReleased))
    record(11, fn);
  if (fn == reinterpret_cast<void *>(&managerD0))
    record(20, fn);
  if (fn == reinterpret_cast<void *>(&managerD1))
    record(21, fn); // D1/D2 may alias
  if (fn == reinterpret_cast<void *>(&componentD0))
    record(30, fn);
  if (fn == reinterpret_cast<void *>(&componentD1))
    record(31, fn);
}
extern "C" void __cyg_profile_func_exit(void *, void *) {}
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __real__ZdaPv(void *);
void deleted(void *p) {
  for (int i = 0; i < 8; ++i)
    if (p && p == watched[i])
      record(i + 1, p);
}
extern "C" void __wrap__ZdlPv(void *p) {
  deleted(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t s) {
  deleted(p);
  __real__ZdlPvm(p, s);
}
extern "C" void __wrap__ZdaPv(void *p) {
  deleted(p);
  __real__ZdaPv(p);
}
extern "C" void
realBase(Component *) asm("__real__ZN4Core8Portable9ComponentD2Ev");
extern "C" void
wrappedBase(Component *p) asm("__wrap__ZN4Core8Portable9ComponentD2Ev");
extern "C" void wrappedBase(Component *p) {
  if (p == watched[5])
    record(40, p);
  realBase(p);
}
extern "C" void realListener(Presonus::UC::NetworkListener *) asm(
    "__real__ZN8Presonus2UC15NetworkListenerD2Ev");
extern "C" void wrappedListener(Presonus::UC::NetworkListener *) asm(
    "__wrap__ZN8Presonus2UC15NetworkListenerD2Ev");
extern "C" void wrappedListener(Presonus::UC::NetworkListener *p) {
  if (p == watched[6])
    record(41, p);
  realListener(p);
}
extern "C" void
realAdd(Presonus::WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__real__ZN8Presonus11WIFIManager11addDelegateEPNS_19WIFIManagerDelegateE");
extern "C" void
wrappedAdd(Presonus::WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__wrap__ZN8Presonus11WIFIManager11addDelegateEPNS_19WIFIManagerDelegateE");
extern "C" void wrappedAdd(Presonus::WIFIManager *m,
                           Presonus::WIFIManagerDelegate *o) {
  record(53, o);
  realAdd(m, o);
}
extern "C" void
realRemove(Presonus::WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__real__ZN8Presonus11WIFIManager14removeDelegateEPNS_"
    "19WIFIManagerDelegateE");
extern "C" void
wrappedRemove(Presonus::WIFIManager *, Presonus::WIFIManagerDelegate *) asm(
    "__wrap__ZN8Presonus11WIFIManager14removeDelegateEPNS_"
    "19WIFIManagerDelegateE");
extern "C" void wrappedRemove(Presonus::WIFIManager *m,
                              Presonus::WIFIManagerDelegate *o) {
  record(51, o);
  realRemove(m, o);
}
namespace Presonus::Surface {
struct NetworkLifecycleProbe {
  static presonus::surface::SurfaceNetworkState &
  state(NetworkSetupComponent &c) {
    return c.state_;
  }
  static void *bridge(NetworkSetupComponent &c) { return c.bridge_.get(); }
};
} // namespace Presonus::Surface
namespace Presonus::UC {
struct NetworkLifecycleProbe {
  static presonus::uc::NetworkAccessObserver *at(NetworkClientManager &m,
                                                 int i) {
    return m.observers_[i];
  }
  static void *items(NetworkClientManager &m) { return m.items_.getItems(); }
  static void *observers(NetworkClientManager &m) {
    return m.observers_.getItems();
  }
  static void populate(NetworkClientManager &m, NetworkItem &item) {
    m.items_.add(&item);
  }
};
} // namespace Presonus::UC
namespace Presonus {
struct WiFiRecoveryProbe {
  static WIFIManagerDelegate *at(WIFIManager &m, int i) {
    return m.delegates[i];
  }
};
} // namespace Presonus
namespace {
[[noreturn]] void unexpectedCall() {
  throw std::logic_error("onServerChanged called an application boundary");
}

class UnusedDependencies final
    : public presonus::surface::SurfaceNetworkDependencies {
public:
  int kind(const NetworkItem &) const override { unexpectedCall(); }
  NetworkItem *associatedItem(const NetworkItem &) const override {
    unexpectedCall();
  }
  void title(const NetworkItem &, Core::CStringBuffer<128> &) const override {
    /* stable empty label in the model */
  }
  const char *host(const NetworkItem &) const override { unexpectedCall(); }
  int mappingCount() const override { unexpectedCall(); }
  const char *mappingName(int) const override { unexpectedCall(); }
  int targetType() const override { return 0; }
  bool stored(const char *, NetworkItem *) const override { unexpectedCall(); }
  void acquire(NetworkItem *) override { unexpectedCall(); }
  void release(NetworkItem *, bool) override { unexpectedCall(); }
  void *component(NetworkItem *) override { unexpectedCall(); }
  void *mixerCast(void *) override { unexpectedCall(); }
  void *dawCast(void *) override { unexpectedCall(); }
  void setMixer(void *) override { unexpectedCall(); }
  void setDAW(void *) override { unexpectedCall(); }
  void setTransport(void *) override { unexpectedCall(); }
  void itemInfo(int, NetworkItem *) override { unexpectedCall(); }
  void storeSelected(const char *, NetworkItem *, int) override {
    unexpectedCall();
  }
  void setNetworkRoot(Component *) override { unexpectedCall(); }
  void selectModelItem(NetworkItem *) override {}
  int wiredAssignMode() const override { unexpectedCall(); }
  void configureNetwork(const char *) override { unexpectedCall(); }
  int resumes = 0, setups = 0;
  void resumeAdaptors() override { ++resumes; }
  void enableNetwork(bool) override { unexpectedCall(); }
  void setupLocalIP() override { ++setups; }
};

class UnusedNetwork final : public presonus::surface::SurfaceNetworkProvider {
public:
  int localAddresses(Core::Sockets::IPAddress *, int) const override {
    unexpectedCall();
  }
  bool parseAddress(Core::Sockets::SocketAddress &,
                    const char *) const override {
    unexpectedCall();
  }
};

struct Offline : presonus::network::WiFiEnvironment {
  int command(const char *) override {
    throw std::logic_error("unexpected command");
  }
  bool exists(const char *) override { return false; }
  void remove(const char *) override {
    throw std::logic_error("unexpected remove");
  }
  bool read(const char *, std::string &) override { return false; }
  bool write(const char *, const std::string &) override {
    throw std::logic_error("unexpected write");
  }
  bool pipe(const char *, std::string &) override {
    throw std::logic_error("unexpected pipe");
  }
  void sleep(unsigned) override { throw std::logic_error("unexpected sleep"); }
  long long milliseconds() override { return 0; }
  std::string tempDirectory() override { return "offline-no-file"; }
  std::vector<std::pair<std::string, std::string>> addresses() override {
    return {};
  }
};
struct Observer : presonus::uc::NetworkAccessObserver {
  NetworkItem *expected = nullptr;
  int acquisitions = 0, releases = 0, id = 0;
  std::vector<int> *order = nullptr;
  void acquired(NetworkItem &item) override {
    assert(&item == expected);
    ++acquisitions;
    if (order)
      order->push_back(id);
  }
  void released(NetworkItem &item) override {
    assert(&item == expected);
    ++releases;
    if (order)
      order->push_back(id);
  }
};
int count(int kind) {
  int n = 0;
  for (int i = 0; i < logCount; ++i)
    n += logEvents[i].kind == kind;
  return n;
}
int index(int kind) {
  for (int i = 0; i < logCount; ++i)
    if (logEvents[i].kind == kind)
      return i;
  return -1;
}
void removeCase(int pos, int n, int variant) {
  Offline offline;
  presonus::network::setWiFiEnvironmentForTesting(&offline);
  {
    Presonus::WIFIManager wifi;
    Component parameters;
    UnusedDependencies deps;
    UnusedNetwork network;
    NetworkItem item(&parameters);
    auto *manager = new NetworkClientManager;
    Observer others[3];
    for (auto &o : others)
      o.expected = &item;
    int prefix = pos < 0 ? n : pos;
    for (int i = 0; i < prefix; ++i)
      manager->subscribe(others[i]);
    logCount = 0;
    recording = true;
    auto *component =
        new NetworkSetupComponent(parameters, deps, network, *manager, wifi);
    recording = false;
    assert(count(52) == 1 && count(53) == 1 && index(52) < index(53));
    auto *identity = Presonus::UC::NetworkLifecycleProbe::at(*manager, prefix);
    assert(static_cast<void *>(identity) ==
           Presonus::Surface::NetworkLifecycleProbe::bridge(*component));
    auto *wifiIdentity = Presonus::WiFiRecoveryProbe::at(wifi, 0);
    assert(wifiIdentity);
    manager->subscribe(*identity);
    assert(manager->subscriptionCount() == prefix + 1);
    for (int i = prefix; i < n - (pos >= 0); ++i)
      manager->subscribe(others[i]);
    if (pos < 0)
      manager->unsubscribe(*identity);
    const int expected = n;
    assert(manager->subscriptionCount() == expected);
    auto &state = Presonus::Surface::NetworkLifecycleProbe::state(*component);
    Presonus::PageComponent page("offline", "offline", 0);
    state.page = &page;
    state.mixers.add(&item);
    state.daws.add(&item);
    assert(state.timer.isExecuting());
    assert(presonus::timing::DelayTimerAccess::get(state.timer).duration ==
           15000);
    component->getObjectForView("networkList", "ListModel");
    assert(state.model);
    watched[0] = &state.timer;
    watched[1] = state.daws.getItems();
    watched[2] = state.mixers.getItems();
    watched[3] = &state;
    watched[4] = state.model;
    watched[5] = component;
    logCount = 0;
    recording = true;
    manager->accessAcquired(item);
    manager->accessReleased(item);
    assert(count(10) == int(pos >= 0) && count(11) == int(pos >= 0));
    assert(Presonus::WiFiRecoveryProbe::at(wifi, 0) == wifiIdentity);
    wifi.adaptersChanged();
    wifi.onIdle();
    assert(deps.resumes == 1 && deps.setups == 1);
    if (variant == 0)
      delete component;
    else {
      if (variant == 1)
        componentD1(component);
      else
        componentD2(component);
      assert(count(6) == 0);
      ::operator delete(component);
    }
    assert(manager->subscriptionCount() == n - int(pos >= 0));
    assert(wifi.delegateCount() == 0);
    assert(count(1) == 1 && count(2) == 1 && count(3) == 1 && count(4) == 1 &&
           count(5) == 1 && count(6) == 1);
    assert(index(5) < index(1) && index(1) < index(2) && index(2) < index(3) &&
           index(3) < index(4) && index(4) < index(40) && index(40) < index(6));
    assert(count(50) == 1 && count(51) == 1 && index(50) < index(51) &&
           index(51) < index(5));
    assert(logEvents[index(51)].pointer == wifiIdentity);
    assert(count(30) == int(variant == 0));
    assert(count(31) == 1);
    const int priorA = count(10), priorR = count(11);
    manager->accessAcquired(item);
    manager->accessReleased(item);
    assert(count(10) == priorA && count(11) == priorR);
    for (int i = 0; i < n - int(pos >= 0); ++i)
      assert(others[i].acquisitions == 2 && others[i].releases == 2);
    wifi.adaptersChanged();
    wifi.onIdle();
    assert(deps.resumes == 1);
    recording = false;
    std::cout << "component variant " << variant << " position " << pos
              << " count " << n << " bridge " << identity << " wifi "
              << wifiIdentity << " events";
    for (int i = 0; i < logCount; ++i)
      std::cout << ' ' << logEvents[i].kind;
    std::cout << '\n';
    for (auto &p : watched)
      p = nullptr;
    Presonus::UC::NetworkLifecycleProbe::populate(*manager, item);
    manager->subscribe(others[0]);
    watched[1] = Presonus::UC::NetworkLifecycleProbe::items(*manager);
    watched[2] = Presonus::UC::NetworkLifecycleProbe::observers(*manager);
    watched[6] = manager;
    logCount = 0;
    recording = true;
    if (variant == 0)
      delete manager;
    else {
      if (variant == 1)
        managerD1(manager);
      else
        managerD2(manager);
      assert(count(7) == 0);
      ::operator delete(manager);
    }
    assert(count(7) == 1 && count(20) == int(variant == 0) && count(21) == 1);
    assert(count(2) == 1 && count(3) == 1 && count(41) == 1);
    assert(index(2) < index(3) && index(3) < index(41) && index(41) < index(7));
    recording = false;
    std::cout << "manager variant " << variant << " events";
    for (int i = 0; i < logCount; ++i)
      std::cout << ' ' << logEvents[i].kind;
    std::cout << '\n';
    for (auto &p : watched)
      p = nullptr;
    // Items remain valid and borrowed after both owner storage paths are gone.
    assert(item.getComponent() == &parameters);
  }
  presonus::network::setWiFiEnvironmentForTesting(nullptr);
}
} // namespace
int main(int argc, char **argv) {
  assert(argc == 2);
  std::ifstream input(argv[1]);
  assert(input);
  char mode;
  int a, b, cases = 0;
  while (input >> mode >> a >> b) {
    if (mode == 'D') {
      NetworkClientManager m;
      Component parameters;
      NetworkItem item(&parameters);
      Observer o[3];
      std::vector<int> order;
      for (int i = 0; i < b; ++i) {
        o[i].expected = &item;
        o[i].id = i;
        o[i].order = &order;
        m.subscribe(o[i]);
      }
      if (a == 8)
        m.accessAcquired(item);
      else {
        assert(a == 12);
        m.accessReleased(item);
      }
      assert(int(order.size()) == b);
      for (int i = 0; i < b; ++i)
        assert(order[i] == i);
    } else {
      assert(mode == 'R');
      for (int v = 0; v < 3; ++v)
        removeCase(a, b, v);
    }
    ++cases;
  }
  assert(cases == 24);
  std::cout << "portable fixture rows " << cases
            << "; owned lifecycle cases 54; exact entry D0/D1/D2 observed; "
               "offline WiFi worker terminated\n";
}
