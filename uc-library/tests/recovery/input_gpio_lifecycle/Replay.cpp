#include "presonus/panel/input_gpio_control.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string>
using E = Presonus::Panel::InputGPIOControl;
namespace {
void *watched = nullptr;
const char *events[128];
int count = 0, frees = 0, base = 0, removes = 0;
void event(const char *s) {
  if (count >= 128)
    std::abort();
  events[count++] = s;
}
void require(bool b) {
  if (!b)
    std::abort();
}
struct IO final : presonus::surface_panel_port::InputPinIO {
  std::string dir;
  explicit IO(std::string d) : dir(std::move(d)) {}
  FILE *open(const char *p, const char *m) override {
    const char *name = std::strstr(p, "/export")      ? "export"
                       : std::strstr(p, "/direction") ? "direction"
                                                      : "value";
    event(name);
    return std::fopen((dir + "/" + name).c_str(), m);
  }
  int printPin(FILE *f, const char *s, int p) override {
    event("print");
    require(p == 99);
    return std::fprintf(f, s, p);
  }
  int close(FILE *f) override {
    event("close");
    return std::fclose(f);
  }
  void formatPath(char *b, std::size_t n, const char *s, int p) override {
    std::snprintf(b, n, s, p);
  }
  std::size_t write(const void *p, std::size_t s, std::size_t n,
                    FILE *f) override {
    event("write");
    return std::fwrite(p, s, n, f);
  }
  int buffering(FILE *f, char *b, int m, std::size_t n) override {
    event("buffer");
    return std::setvbuf(f, b, m, n);
  }
  void rewind(FILE *f) override {
    event("rewind");
    std::rewind(f);
  }
  int flush(FILE *f) override {
    event("flush");
    return std::fflush(f);
  }
  int get(FILE *f) override {
    event("get");
    return std::fgetc(f);
  }
  void notify(Presonus::Panel::PinStateObserver *o, int p, int v) override {
    event("notify");
    o->pinStateChanged(p, v);
  }
  void log(const char *) override { event("log"); }
};
} // namespace
#define BIND(name, symbol, args) extern "C" void name args asm(symbol)
BIND(c1, "_ZN8Presonus5Panel16InputGPIOControlC1Eiibb",
     (void *, int, int, bool, bool));
BIND(c2, "_ZN8Presonus5Panel16InputGPIOControlC2Eiibb",
     (void *, int, int, bool, bool));
BIND(d1, "_ZN8Presonus5Panel16InputGPIOControlD1Ev", (void *));
BIND(d0, "_ZN8Presonus5Panel16InputGPIOControlD0Ev", (void *));
BIND(realBC, "__real__ZN8Presonus5Panel7ControlC2Ei", (void *, int));
BIND(wrapBC, "__wrap__ZN8Presonus5Panel7ControlC2Ei", (void *, int));
extern "C" void wrapBC(void *p, int t) {
  event("Control.C2");
  require(p == watched && t == 7);
  realBC(p, t);
}
BIND(realPC, "__real__ZN8Presonus5Panel8InputPinC1EiPNS0_16PinStateObserverE",
     (void *, int, Presonus::Panel::PinStateObserver *));
BIND(wrapPC, "__wrap__ZN8Presonus5Panel8InputPinC1EiPNS0_16PinStateObserverE",
     (void *, int, Presonus::Panel::PinStateObserver *));
extern "C" void wrapPC(void *p, int n, Presonus::Panel::PinStateObserver *o) {
  event("InputPin.C1");
  require(n == -1 && !o);
  realPC(p, n, o);
}
extern "C" int realSetup(void *, int, Presonus::Panel::PinStateObserver *) asm(
    "__real__ZN8Presonus5Panel8InputPin5setupEiPNS0_16PinStateObserverE");
extern "C" int wrapSetup(void *, int, Presonus::Panel::PinStateObserver *) asm(
    "__wrap__ZN8Presonus5Panel8InputPin5setupEiPNS0_16PinStateObserverE");
extern "C" int wrapSetup(void *p, int n, Presonus::Panel::PinStateObserver *o) {
  event("setup");
  require(n == 99 && o == static_cast<Presonus::Panel::PinStateObserver *>(
                              static_cast<E *>(watched)));
  return realSetup(p, n, o);
}
BIND(realRead, "__real__ZN8Presonus5Panel8InputPin13read_debounceEv", (void *));
BIND(wrapRead, "__wrap__ZN8Presonus5Panel8InputPin13read_debounceEv", (void *));
extern "C" void wrapRead(void *p) {
  event("read_debounce");
  realRead(p);
}
BIND(realPD, "__real__ZN8Presonus5Panel8InputPinD1Ev", (void *));
BIND(wrapPD, "__wrap__ZN8Presonus5Panel8InputPinD1Ev", (void *));
extern "C" void wrapPD(void *p) {
  event("InputPin.D1");
  realPD(p);
}
BIND(realBD, "__real__ZN8Presonus5Panel7ControlD2Ev", (void *));
BIND(wrapBD, "__wrap__ZN8Presonus5Panel7ControlD2Ev", (void *));
extern "C" void wrapBD(void *p) {
  event("Control.D2");
  require(p == watched);
  ++base;
  realBD(p);
}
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
  event("removeObserver");
  ++removes;
  realRemove(p, o);
}
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
void freed(void *p) {
  if (p == watched && p) {
    event("deallocate");
    require(base == 1 && removes == 3);
    ++frees;
    watched = nullptr;
  }
}
extern "C" void __wrap__ZdlPv(void *p) {
  freed(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  freed(p);
  __real__ZdlPvm(p, n);
}
[[gnu::noipa]] void virtualDelete(Presonus::Panel::Control *p) { delete p; }
int main(int argc, char **argv) {
  require(argc == 2);
  IO io(argv[1]);
  auto *prev = presonus::surface_panel_port::setInputPinConstructionIO(&io);
  for (int variant = 1; variant <= 2; ++variant)
    for (int mode = 0; mode < 3; ++mode)
      for (int bits = 0; bits < 8; ++bits) {
        {
          FILE *f = std::fopen((io.dir + "/value").c_str(), "w");
          require(f);
          std::fputc((bits & 4) ? '1' : '0', f);
          std::fclose(f);
        }
        Core::Portable::ParamInfo info{};
        info.maxValue = 1;
        Core::Portable::NumericParam a(info), b(info), c(info);
        watched = ::operator new(sizeof(E));
        count = base = removes = frees = 0;
        (variant == 1 ? c1 : c2)(watched, 7, 99, bits & 1, bits & 2);
        auto *p = static_cast<E *>(watched);
        auto &pin = presonus::panel::InputGPIOAccess::pin(*p);
        require(presonus::panel::ControlAccess::tag(*p) == 7 &&
                presonus::surface_panel_port::InputPinAccess::number(pin) ==
                    99 &&
                presonus::surface_panel_port::InputPinAccess::observer(pin) ==
                    static_cast<Presonus::Panel::PinStateObserver *>(p));
        const char *ctor[] = {
            "Control.C2", "InputPin.C1",   "setup",  "export", "print",
            "close",      "direction",     "write",  "close",  "value",
            "buffer",     "read_debounce", "rewind", "flush",  "get"};
        require(count == 15);
        for (int i = 0; i < 15; ++i)
          require(std::strcmp(events[i], ctor[i]) == 0);
        a.addObserver(p);
        b.addObserver(p);
        c.addObserver(p);
        presonus::panel::ControlAccess::parameter(*p) = &a;
        presonus::panel::ControlAccess::altParameter(*p) = &b;
        presonus::panel::ControlAccess::tertiaryParameter(*p) = &c;
        const int pinNumber =
            presonus::surface_panel_port::InputPinAccess::number(pin);
        const int pinState =
            presonus::surface_panel_port::InputPinAccess::state(pin);
        const int pinLast =
            presonus::surface_panel_port::InputPinAccess::last(pin);
        const int tag = presonus::panel::ControlAccess::tag(*p);
        const bool observerMatches =
            presonus::surface_panel_port::InputPinAccess::observer(pin) ==
            static_cast<Presonus::Panel::PinStateObserver *>(p);
        std::string ctorTrace;
        for (int i = 0; i < count; ++i) {
          if (i)
            ctorTrace += ",";
          ctorTrace += events[i];
        }
        count = 0;
        if (mode == 0)
          d1(p);
        else if (mode == 1)
          d0(p);
        else
          virtualDelete(p);
        const char *dtor[] = {
            "InputPin.D1",    "close",          "Control.D2", "removeObserver",
            "removeObserver", "removeObserver", "deallocate"};
        require(count == (mode == 0 ? 6 : 7));
        for (int i = 0; i < count; ++i)
          require(std::strcmp(events[i], dtor[i]) == 0);
        require(base == 1 && removes == 3 && frees == (mode == 0 ? 0 : 1));
        std::string dtorTrace;
        for (int i = 0; i < count; ++i) {
          if (i)
            dtorTrace += ",";
          dtorTrace += events[i];
        }
        std::printf("{\"ctor\":%d,\"mode\":%d,\"flags_sample\":%d,\"tag\":%d,"
                    "\"pin\":%d,\"state\":%d,\"last\":%d,\"observer_matches\":%"
                    "d,\"ctor_trace\":\"%s\",\"dtor_trace\":\"%s\",\"cleanup\":"
                    "%d,\"remove\":%d,\"free\":%d}\n",
                    variant, mode, bits, tag, pinNumber, pinState, pinLast,
                    observerMatches, ctorTrace.c_str(), dtorTrace.c_str(), base,
                    removes, frees);
        if (mode == 0) {
          watched = nullptr;
          ::operator delete(p);
        }
      }
  presonus::surface_panel_port::setInputPinConstructionIO(prev);
  std::puts("passed 48 real-provider host lifecycle cases");
}
