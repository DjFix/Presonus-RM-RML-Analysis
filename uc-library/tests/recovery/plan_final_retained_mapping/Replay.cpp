#include "presonus/ColorMapping.hpp"
#include "presonus/IMainScreenPageController.hpp"
#include "presonus/MappingTable.hpp"
#include "presonus/surface_panel/ControlHelpers.hpp"
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <new>
#include <sstream>
#include <string>
#include <vector>
using Table = Presonus::MappingTable;
using Control = Presonus::Panel::Control;
using LED = Presonus::Panel::LEDControl;
using Alias = Core::Portable::AliasParam;
using Parameter = Core::Portable::Parameter;
namespace {
void require(bool value) {
  if (!value)
    std::abort();
}
bool active = false;
int depth = 0, vanish = 0;
bool allocationTrace = false;
int failureStage = 0;
void *latestAllocation = nullptr;
Table::Item *item = nullptr;
Alias *primaryAlias = nullptr, *altAlias = nullptr, *tertiaryAlias = nullptr;
std::vector<std::string> events;
void event(const std::string &value) {
  if (active && !depth)
    events.push_back(value);
}
struct ProviderCall {
  ProviderCall() { ++depth; }
  ~ProviderCall() { --depth; }
};
std::string joined() {
  std::string out;
  for (auto &v : events)
    out += v + ";";
  return out;
}
Core::Portable::ParamInfo info{};
struct TrackedAlias : Alias {
  using Alias::Alias;
  void *castTo(int tag) override {
    event("castAlias");
    return Alias::castTo(tag);
  }
};
struct TrackedParameter : Core::Portable::NumericParam {
  using Core::Portable::NumericParam::NumericParam;
  void *castTo(int tag) override {
    event("castAlias");
    return Core::Portable::NumericParam::castTo(tag);
  }
};
template <class Base> struct TrackedControl : Base {
  using Base::Base;
  // Test-only virtual receiver mode. Actual base binding/observer operations
  // still run; nonzero modes exercise the original app's virtual-mode branch,
  // not a claim that the concrete base Control supplies nonzero modes.
  int dynamicMode = 0;
  void *castTo(int tag) override {
    event("castLED");
    ProviderCall guard;
    return Base::castTo(tag);
  }
  bool setParameter(Parameter *p, int mode) override {
    event("setParameter");
    bool result;
    {
      ProviderCall guard;
      result = Base::setParameter(p, mode);
    }
    dynamicMode = p ? mode : 0;
    if (active && vanish == 1)
      item->control = nullptr;
    return result;
  }
  int getParameterMode() const override {
    event("getMode");
    ProviderCall guard;
    require(Base::getParameterMode() == 0);
    return dynamicMode;
  }
  bool setAltParameter(Parameter *p) override {
    event("setAlt");
    bool result;
    {
      ProviderCall guard;
      result = Base::setAltParameter(p);
    }
    if (active && vanish == 3)
      item->control = nullptr;
    return result;
  }
  bool setTertiaryParameter(Parameter *p) override {
    event("setTertiary");
    bool result;
    {
      ProviderCall guard;
      result = Base::setTertiaryParameter(p);
    }
    if (active && vanish == 4)
      item->control = nullptr;
    return result;
  }
  void paramChanged(Parameter *p, int msg) override {
    event("notify");
    {
      ProviderCall guard;
      Base::paramChanged(p, msg);
    }
    if (active && !depth && vanish == 2)
      item->control = nullptr;
  }
  void broadcastValue(int value) override {
    event("broadcast");
    ProviderCall guard;
    Base::broadcastValue(value);
  }
};
struct Page : Presonus::IMainScreenPageController {
  bool connectParameter(const char *, Parameter *) override { std::abort(); }
  void disconnectMappables() override { event("page"); }
  const char *getPageName() const override { std::abort(); }
};
} // namespace
#define WRAP_GET(NAME, TEXT)                                                   \
  extern "C" Parameter *__real__ZNK8Presonus5Panel7Control##NAME##Ev(          \
      const Control *);                                                        \
  extern "C" Parameter *__wrap__ZNK8Presonus5Panel7Control##NAME##Ev(          \
      const Control *p) {                                                      \
    event(TEXT);                                                               \
    ProviderCall guard;                                                        \
    return __real__ZNK8Presonus5Panel7Control##NAME##Ev(p);                    \
  }
WRAP_GET(12getParameter, "getParameter")
WRAP_GET(15getAltParameter, "getAlt")
WRAP_GET(20getTertiaryParameter, "getTertiary")
extern "C" void
__real__ZN4Core8Portable10AliasParam11setOriginalEPNS0_9ParameterE(Alias *,
                                                                   Parameter *);
extern "C" void
__wrap__ZN4Core8Portable10AliasParam11setOriginalEPNS0_9ParameterE(
    Alias *p, Parameter *v) {
  event(std::string("detach:") + (p == altAlias        ? "alt"
                                  : p == tertiaryAlias ? "tertiary"
                                                       : "primary"));
  ProviderCall guard;
  __real__ZN4Core8Portable10AliasParam11setOriginalEPNS0_9ParameterE(p, v);
}
extern "C" int
__real__ZN8Presonus12MappingTable4Item13translateModeEPKc(const char *);
extern "C" int
__wrap__ZN8Presonus12MappingTable4Item13translateModeEPKc(const char *v) {
  event("mode");
  ProviderCall guard;
  return __real__ZN8Presonus12MappingTable4Item13translateModeEPKc(v);
}
#define WRAP_LED(NAME, TYPE, TEXT)                                             \
  extern "C" void __real__ZN8Presonus5Panel10LEDControl##NAME(LED *, TYPE);    \
  extern "C" void __wrap__ZN8Presonus5Panel10LEDControl##NAME(LED *p,          \
                                                              TYPE v) {        \
    event(TEXT);                                                               \
    ProviderCall guard;                                                        \
    __real__ZN8Presonus5Panel10LEDControl##NAME(p, v);                         \
  }
WRAP_LED(8setColorE12RGBLedColors, RGBLedColors,
         std::string("color:") + std::to_string(int(v)))
WRAP_LED(12setBlinkModeENS1_9BlinkModeE, LED::BlinkMode, "blink")
WRAP_LED(14setInverseModeEb, bool, "inverse")
extern "C" RGBLedColors
__real__ZN8Presonus12ColorMapping14enumFromStringERKN4Core11ConstStringE12RGBLedColors(
    const Core::ConstString &, RGBLedColors);
extern "C" RGBLedColors
__wrap__ZN8Presonus12ColorMapping14enumFromStringERKN4Core11ConstStringE12RGBLedColors(
    const Core::ConstString &v, RGBLedColors fallback) {
  event("colorEnum");
  ProviderCall guard;
  return __real__ZN8Presonus12ColorMapping14enumFromStringERKN4Core11ConstStringE12RGBLedColors(
      v, fallback);
}
extern "C" bool
__real__ZN8Presonus7Surface20SurfaceRootComponent18isTransportControlEPKc(
    Presonus::Surface::SurfaceRootComponent *, const char *);
extern "C" bool
__wrap__ZN8Presonus7Surface20SurfaceRootComponent18isTransportControlEPKc(
    Presonus::Surface::SurfaceRootComponent *p, const char *n) {
  event(std::string("transport:") + n);
  ProviderCall guard;
  return __real__ZN8Presonus7Surface20SurfaceRootComponent18isTransportControlEPKc(
      p, n);
}
extern "C" bool
__real__ZN8Presonus7Surface20SurfaceRootComponent17isMappableControlEPKc(
    Presonus::Surface::SurfaceRootComponent *, const char *);
extern "C" bool
__wrap__ZN8Presonus7Surface20SurfaceRootComponent17isMappableControlEPKc(
    Presonus::Surface::SurfaceRootComponent *p, const char *n) {
  event(std::string("mappable:") + n);
  ProviderCall guard;
  return __real__ZN8Presonus7Surface20SurfaceRootComponent17isMappableControlEPKc(
      p, n);
}
extern "C" void *__real__Znwm(std::size_t);
extern "C" void *__wrap__Znwm(std::size_t size) {
  if (allocationTrace && size == sizeof(Alias)) {
    event("allocate");
    if (failureStage == 1)
      throw std::bad_alloc();
    latestAllocation = __real__Znwm(size);
    return latestAllocation;
  }
  return __real__Znwm(size);
}
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPvm(void *p, std::size_t size) {
  if (allocationTrace && p == latestAllocation)
    event("delete");
  __real__ZdlPvm(p, size);
}
extern "C" void __real__ZN4Core8Portable10AliasParamC1ERKNS0_9ParamInfoEb(
    Alias *, const Core::Portable::ParamInfo &, bool);
extern "C" void __wrap__ZN4Core8Portable10AliasParamC1ERKNS0_9ParamInfoEb(
    Alias *p, const Core::Portable::ParamInfo &v, bool owns) {
  if (allocationTrace) {
    event("aliasCtor");
    if (failureStage == 2)
      throw std::bad_alloc();
  }
  ProviderCall guard;
  __real__ZN4Core8Portable10AliasParamC1ERKNS0_9ParamInfoEb(p, v, owns);
}
extern "C" void ctor1(Table *) asm("_ZN8Presonus12MappingTableC1Ev");
extern "C" void ctor2(Table *) asm("_ZN8Presonus12MappingTableC2Ev");
int main() {
  std::string op, name, expected, colorText;
  int delegate, kind, alias, primary, mode, alt, tertiary, pages, itemCount;
  unsigned count = 0;
  while (std::cin >> op) {
    std::cin >> std::quoted(name) >> delegate >> kind >> alias >> primary >>
        mode >> alt >> tertiary >> vanish >> pages >> std::quoted(colorText) >>
        itemCount >> std::quoted(expected);
    require(bool(std::cin));
    Table table;
    for (int i = 0; i < itemCount; ++i)
      table.addItem(name.c_str());
    item = table.findItem(name.c_str());
    require(item);
    // Permit the oracle's null-alias domain while retaining ownership
    // externally.
    Alias *owned = item->alias;
    primaryAlias = alias ? owned : nullptr;
    item->alias = primaryAlias;
    TrackedAlias a(info), b(info);
    TrackedParameter plainA(info), plainB(info), original(info);
    altAlias = &a;
    tertiaryAlias = &b;
    a.setOriginal(&original);
    b.setOriginal(&original);
    if (primaryAlias)
      primaryAlias->setOriginal(&original);
    TrackedControl<Control> control(1);
    TrackedControl<LED> led(1, 2, 3);
    Control *p = kind == 2   ? static_cast<Control *>(&led)
                 : kind == 1 ? static_cast<Control *>(&control)
                             : nullptr;
    item->control = p;
    item->defaultColor = colorText.c_str();
    if (p) {
      p->setParameter(primary == 1   ? primaryAlias
                      : primary == 2 ? static_cast<Parameter *>(&plainA)
                                     : nullptr,
                      mode);
      p->setAltParameter(alt == 2   ? static_cast<Parameter *>(&a)
                         : alt == 1 ? &plainA
                                    : nullptr);
      p->setTertiaryParameter(tertiary == 2   ? static_cast<Parameter *>(&b)
                              : tertiary == 1 ? &plainB
                                              : nullptr);
    }
    Presonus::Surface::SurfaceRootComponent root;
    if (delegate)
      table.bindDelegate(&root);
    Page page;
    for (int i = 0; i < pages; ++i)
      table.addMainScreenPage(&page);
    events.clear();
    active = true;
    if (op == "M")
      table.disconnectMixerParams();
    else
      table.disconnectTransportParams();
    active = false;
    if (joined() != expected) {
      std::cerr << "case " << count << " " << op << " " << name
                << " kind=" << kind << " alias=" << alias
                << " primary=" << primary << " mode=" << mode << " alt=" << alt
                << " tertiary=" << tertiary << " vanish=" << vanish
                << "\nexpected " << expected << "\nactual " << joined() << "\n";
      return 1;
    }
    bool selected = op == "M"
                        ? (!delegate || !root.isMappableControl(name.c_str()))
                        : (delegate && root.isTransportControl(name.c_str()));
    if (primaryAlias)
      require(primaryAlias->getOriginal() == (selected ? nullptr : &original));
    if (selected && p && !(vanish == 1 || vanish == 2)) {
      if (alt == 2)
        require(a.getOriginal() == nullptr);
      else
        require(p->getAltParameter() == nullptr);
      if (vanish != 3) {
        if (tertiary == 2)
          require(b.getOriginal() == nullptr);
        else
          require(p->getTertiaryParameter() == nullptr);
      }
    }
    // Restore portable owned alias for table destruction after panel lifetimes.
    item->alias = owned;
    ++count;
  }
  std::cout << "PASS " << count
            << " independent native traces with actual CCL/Panel/Surface "
               "providers; exact disconnect scope\n";
}
