#include "core/portable/coreparaminfo.h"
#include "presonus/PotControl.hpp"
#include <cassert>
#include <iostream>
#include <string>
using namespace Core;
using namespace Core::Portable;
using Presonus::PotControl;
namespace {
struct Pot : PotControl {
  int invalidations = 0;
  int frameAtInvalidation = 0;
  Pot() : PotControl(Rect(1, 2, 30, 40)) {}
  void invalidate(RectRef) override {
    ++invalidations;
    frameAtInvalidation = portableState().previousValue;
  }
  void bind(Parameter *p) { parameter = p; }
};
struct FramePot : Pot {
  int calls = 0;
  int selected = 0;
  void setFrame(int frame) override {
    ++calls;
    selected = frame;
  }
};
const ParamInfo probeInfo =
    PARAM_FLOAT(1, "probe", 0, 1, 0, 1, nullptr, 0, 0, 0);
struct Param : NumericParam {
  float value;
  mutable int reads = 0;
  explicit Param(float v) : NumericParam(probeInfo), value(v) {}
  ParamValue getNormalized() const override {
    ++reads;
    return value;
  }
};
struct BitmapProbe : Bitmap {
  int references() const { return useCount; }
};
void *watched = nullptr;
BitmapProbe *resources[3] = {};
int frees = 0, bases = 0;
} // namespace
extern "C" void pd0(PotControl *) asm("_ZN8Presonus10PotControlD0Ev");
extern "C" void pd1(PotControl *) asm("_ZN8Presonus10PotControlD1Ev");
extern "C" void pd2(PotControl *) asm("_ZN8Presonus10PotControlD2Ev");
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __real__ZN4Core8Portable7ControlD2Ev(Control *);
extern "C" void __wrap__ZdlPv(void *p) {
  if (p == watched)
    ++frees;
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  if (p == watched)
    ++frees;
  __real__ZdlPvm(p, n);
}
extern "C" void __wrap__ZN4Core8Portable7ControlD2Ev(Control *p) {
  if (p == watched) {
    ++bases;
    for (auto *b : resources)
      assert(b->references() == 0);
    assert(frees == 0);
  }
  __real__ZN4Core8Portable7ControlD2Ev(p);
}
int main() {
  std::string mode;
  while (std::cin >> mode) {
    if (mode == "set") {
      int old, frame;
      std::cin >> old >> frame;
      Pot p;
      p.portableBindDrawState(0, old, 4, 0);
      p.PotControl::setFrame(frame);
      std::cout << p.portableState().previousValue << ' ' << p.invalidations
                << ' ' << (p.invalidations ? p.frameAtInvalidation : 0);
    } else if (mode == "change") {
      int present, flags, count;
      float value;
      std::cin >> present >> flags >> count >> value;
      Param parameter(value);
      FramePot p;
      p.bind(present ? &parameter : nullptr);
      p.portableBindDrawState(0, -1, count, flags);
      p.PotControl::changeFrames();
      p.bind(nullptr);
      std::cout << p.calls << ' ' << p.selected << ' ' << parameter.reads;
    } else if (mode == "ctor") {
      PotControl p(Rect(1, 2, 30, 40));
      auto s = p.portableState();
      assert(p.getSize() == Rect(1, 2, 30, 40));
      assert(p.getParameter() == nullptr);
      std::cout << s.options << ' ' << s.focusMode << ' ' << s.previousValue
                << ' ' << s.frameCount << ' '
                << (!s.image && !s.strip && !s.slice);
    } else if (mode == "destroy") {
      int variant, resourceMode;
      std::cin >> variant >> resourceMode;
      BitmapProbe image, strip, slice;
      resources[0] = &image;
      resources[1] = &strip;
      resources[2] = &slice;
      auto *p = new PotControl(Rect(0, 0, 1, 1));
      if (resourceMode == 1)
        p->portableBindBitmaps(&image, &strip, &slice);
      if (resourceMode == 2)
        p->portableBindBitmaps(&image, &image, &image);
      watched = p;
      frees = bases = 0;
      if (variant == 0)
        pd0(p);
      else if (variant == 1)
        pd1(p);
      else {
        assert(variant == 2);
        pd2(p);
      }
      std::cout << frees << ' ' << bases << ' ' << image.references() << ' '
                << strip.references() << ' ' << slice.references();
      watched = nullptr;
      if (variant != 0)
        ::operator delete(p);
    } else
      return 2;
    std::cout << '\n';
  }
}
