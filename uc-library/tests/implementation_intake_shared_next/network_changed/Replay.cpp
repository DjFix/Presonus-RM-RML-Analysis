#include "core/system/coredebug.h"
#include "presonus/PageComponent.hpp"
#include "presonus/network/WIFIManager.hpp"
#include "presonus/surface/NetworkSetupComponent.hpp"
#include <array>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>
using namespace Core::Portable;
static bool capture = false;
static unsigned singletonConstructs;
static std::vector<std::string> events;
std::string quote(const char *text) {
  std::string out = "\"";
  for (; *text; ++text) {
    if (*text == '\\' || *text == '"')
      out += '\\';
    if (*text == '\n')
      out += "\\n";
    else if (*text == '\r')
      out += "\\r";
    else
      out += *text;
  }
  return out + '"';
}
void emit(std::string text) {
  if (capture)
    events.push_back(std::move(text));
}
struct Environment final : presonus::network::WiFiEnvironment {
  std::vector<std::pair<std::string, std::string>> input;
  int command(const char *) override { std::abort(); }
  bool exists(const char *) override { std::abort(); }
  void remove(const char *) override { std::abort(); }
  bool read(const char *, std::string &) override { std::abort(); }
  bool write(const char *, const std::string &) override { std::abort(); }
  bool pipe(const char *, std::string &) override { std::abort(); }
  void sleep(unsigned) override { std::abort(); }
  long long milliseconds() override { return 0; }
  std::string tempDirectory() override { return "/offline-unused"; }
  std::vector<std::pair<std::string, std::string>> addresses() override {
    return input;
  }
};
struct PageBindings final : presonus::page::Bindings {
  const Presonus::PageComponent *page = nullptr;
  bool visible = false;
  void *castOwner(void *owner, int classId) const override {
    if (owner != this || classId != 1296843588)
      std::abort();
    return owner;
  }
  const void *currentPage(void *) const override {
    emit(std::string("[\"visible\",") + (visible ? "1]" : "0]"));
    return visible ? page : nullptr;
  }
  void stopTextInput(void *, bool) const override { std::abort(); }
  bool isEditingText(void *) const override { std::abort(); }
};
struct Registry : Component {
  void add(Parameter *p) { paramList.add(p); }
};
struct Text final : StringParam {
  int actor;
  Text(const ParamInfo &i, int actor) : StringParam(i), actor(actor) {}
  void fromString(const char *text, bool edit) override {
    emit("[\"set\"," + std::to_string(actor) + "," + quote(text) + "," +
         std::to_string(edit) + "]");
    StringParam::fromString(text, edit);
  }
  void toString(char *text, int capacity) const override {
    StringParam::toString(text, capacity);
    emit("[\"toString\"," + std::to_string(actor) + "," + quote(text) + "]");
  }
};
extern "C" const char *realWired(const Presonus::WIFIManager *) asm(
    "__real__ZNK8Presonus11WIFIManager13getEthernetIPEv");
extern "C" const char *wrapWired(const Presonus::WIFIManager *) asm(
    "__wrap__ZNK8Presonus11WIFIManager13getEthernetIPEv");
extern "C" const char *wrapWired(const Presonus::WIFIManager *p) {
  auto *text = realWired(p);
  emit("[\"getter\",\"wired\"," + quote(text) + "]");
  return text;
}
extern "C" const char *realWifi(const Presonus::WIFIManager *) asm(
    "__real__ZNK8Presonus11WIFIManager9getWifiIPEv");
extern "C" const char *wrapWifi(const Presonus::WIFIManager *) asm(
    "__wrap__ZNK8Presonus11WIFIManager9getWifiIPEv");
extern "C" const char *wrapWifi(const Presonus::WIFIManager *p) {
  auto *text = realWifi(p);
  emit("[\"getter\",\"wifi\"," + quote(text) + "]");
  return text;
}
extern "C" void
realC1(Presonus::WIFIManager *) asm("__real__ZN8Presonus11WIFIManagerC1Ev");
extern "C" void
wrapC1(Presonus::WIFIManager *) asm("__wrap__ZN8Presonus11WIFIManagerC1Ev");
extern "C" void wrapC1(Presonus::WIFIManager *p) {
  realC1(p);
  if (capture) {
    ++singletonConstructs;
    emit("[\"construct\"]");
  }
}
extern "C" void
realC2(Presonus::WIFIManager *) asm("__real__ZN8Presonus11WIFIManagerC2Ev");
extern "C" void
wrapC2(Presonus::WIFIManager *) asm("__wrap__ZN8Presonus11WIFIManagerC2Ev");
extern "C" void wrapC2(Presonus::WIFIManager *p) {
  realC2(p);
  if (capture) {
    ++singletonConstructs;
    emit("[\"construct\"]");
  }
}
extern "C" void realDebug(const char *,
                          ...) asm("__real__ZN4Core11DebugPrintfEPKcz");
extern "C" void wrapDebug(const char *,
                          ...) asm("__wrap__ZN4Core11DebugPrintfEPKcz");
extern "C" void wrapDebug(const char *format, ...) {
  std::va_list args;
  va_start(args, format);
  if (std::strncmp(format, "NetworkSetupComponent::setupLocalIP: ", 35) == 0) {
    const char *text = va_arg(args, const char *);
    emit("[\"debug\"," + quote(format) + "," + quote(text) + "]");
    realDebug(format, text);
  } else {
    char rendered[STRING_STACK_SPACE_MAX];
    std::vsnprintf(rendered, STRING_STACK_SPACE_MAX - 1, format, args);
    rendered[STRING_STACK_SPACE_MAX - 1] = 0;
    realDebug("%s", rendered);
  }
  va_end(args);
}

struct Dependencies final : presonus::surface::SurfaceNetworkDependencies {
  int kind(const Presonus::UC::NetworkItem &) const override { std::abort(); }
  Presonus::UC::NetworkItem *
  associatedItem(const Presonus::UC::NetworkItem &) const override {
    std::abort();
  }
  void title(const Presonus::UC::NetworkItem &,
             Core::CStringBuffer<128> &) const override {
    std::abort();
  }
  const char *host(const Presonus::UC::NetworkItem &) const override {
    std::abort();
  }
  int mappingCount() const override { std::abort(); }
  const char *mappingName(int) const override { std::abort(); }
  int targetType() const override { std::abort(); }
  bool stored(const char *, Presonus::UC::NetworkItem *) const override {
    std::abort();
  }
  void acquire(Presonus::UC::NetworkItem *) override { std::abort(); }
  void release(Presonus::UC::NetworkItem *, bool) override { std::abort(); }
  void *component(Presonus::UC::NetworkItem *) override { std::abort(); }
  void *mixerCast(void *) override { std::abort(); }
  void *dawCast(void *) override { std::abort(); }
  void setMixer(void *) override { std::abort(); }
  void setDAW(void *) override { std::abort(); }
  void setTransport(void *) override { std::abort(); }
  void itemInfo(int, Presonus::UC::NetworkItem *) override { std::abort(); }
  void storeSelected(const char *, Presonus::UC::NetworkItem *, int) override {
    std::abort();
  }
  void setNetworkRoot(Core::Portable::Component *) override { std::abort(); }
  void selectModelItem(Presonus::UC::NetworkItem *) override { std::abort(); }
  int wiredAssignMode() const override { std::abort(); }
  void configureNetwork(const char *) override { std::abort(); }
  void resumeAdaptors() override { std::abort(); }
  void enableNetwork(bool) override { std::abort(); }
  void setupLocalIP() override { std::abort(); }
};
int main(int argc, char **argv) {
  if (argc != 6)
    return 2;
  const int visible = std::atoi(argv[1]), mask = std::atoi(argv[2]),
            manual = std::atoi(argv[3]), addresses = std::atoi(argv[4]),
            initial = std::atoi(argv[5]);
  Environment environment;
  switch (addresses) {
  case 0:
    break;
  case 1:
    environment.input = {{"eth0", "192.0.2.1"}, {"wlan0", "198.51.100.2"}};
    break;
  case 2:
    environment.input = {{"wlan1", "203.0.113.3"},
                         {"eth0", "192.0.2.4"},
                         {"wlan0", "198.51.100.5"}};
    break;
  case 3:
    environment.input = {
        {"lo", "127.0.0.1"}, {"eth0", "192.0.2.6"}, {"eth0", "192.0.2.7"}};
    break;
  default:
    return 3;
  }
  presonus::network::setWiFiEnvironmentForTesting(&environment);
  Presonus::WIFIManager argument;
  if (initial)
    (void)Presonus::WIFIManager::instance();
  PageBindings binding;
  Presonus::PageComponent page(&binding, binding);
  binding.page = &page;
  binding.visible = visible;
  std::array<ParamInfo, 3> infos{};
  Registry parameters;
  const int tags[] = {18, 26, 19};
  for (int i = 0; i < 3; ++i) {
    if (!(mask & (1 << i)))
      continue;
    infos[i].type = ParamInfo::kString;
    infos[i].tag = tags[i];
    auto *p = new Text(infos[i], tags[i]);
    parameters.add(p);
    p->fromString(i == 0   ? "old18"
                  : i == 1 ? "old26"
                  : manual ? "manual-value"
                           : "",
                  false);
  }
  Dependencies dependencies;
  presonus::surface::SurfaceNetworkProvider network;
  Presonus::DelayTimer timer(100.f);
  presonus::surface::SurfaceNetworkState state{parameters, dependencies,
                                               network, timer};
  state.page = &page;
  Presonus::Surface::NetworkSetupComponent subject(state);
  events.clear();
  capture = true;
  subject.networkChanged(argument);
  capture = false;
  std::cout << "RESULT {\"values\":[";
  for (int i = 0; i < 3; ++i) {
    if (i)
      std::cout << ',';
    auto *p = parameters.getParameterByTag(tags[i]);
    if (!p)
      std::cout << "\"missing\"";
    else {
      char text[512]{};
      p->toString(text, sizeof text);
      std::cout << quote(text);
    }
  }
  std::cout << "],\"events\":[";
  for (unsigned i = 0; i < events.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << events[i];
  }
  std::cout << "],\"singleton_constructs\":" << singletonConstructs << "}\n";
  presonus::network::setWiFiEnvironmentForTesting(nullptr);
}
