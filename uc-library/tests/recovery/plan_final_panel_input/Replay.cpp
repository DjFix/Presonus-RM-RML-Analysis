#include "core/portable/coreparams.h"
#include "presonus/panel/encoder_control.hpp"
#include "presonus/panel/pot_fader_control.hpp"
#include "presonus/panel/registrar_group_registry.hpp"
#include "presonus/panel/registrar_input_binding.hpp"
#include <array>
#include <cassert>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <vector>
using namespace Presonus::Panel;
struct Case {
  std::string method;
  int index, value, mapping, control, cast, listeners, typedMutate,
      listenerMutate, callback, seed;
};
static Case current;
static std::vector<std::string> trace;
static presonus::panel_binding::RegistrarInputState *state;
static std::array<ControlRegistrar::Delegate *, 4> *firstBuffer, *secondBuffer;
static ControlRegistrar *active;
static bool capturing = false;
static int notifications;
template <class... T> void event(const char *name, T... args) {
  if (!capturing)
    return;
  std::ostringstream out;
  out << name;
  ((out << ':' << args), ...);
  trace.push_back(out.str());
}
static void actionMutation() {
  if (capturing && current.typedMutate) {
    state->delegates = secondBuffer->data();
    state->delegateCount = 2;
  }
}
class CaptureEncoder final : public EncoderControl {
public:
  explicit CaptureEncoder(int tag) : EncoderControl(tag) {}
  void *castTo(int tag) override {
    event("cast", tag);
    return EncoderControl::castTo(tag);
  }
  void receiveValue(int value) override {
    event("receive", value);
    EncoderControl::receiveValue(value);
    actionMutation();
  }
};
class CapturePot final : public PotControl {
public:
  explicit CapturePot(int tag) : PotControl(tag) {}
  void *castTo(int tag) override {
    event("cast", tag);
    return PotControl::castTo(tag);
  }
  void receiveValue(int value) override {
    event("receive", value);
    PotControl::receiveValue(value);
    actionMutation();
  }
};
class CaptureFader final : public FaderControl {
public:
  explicit CaptureFader(int tag) : FaderControl(tag) {}
  void *castTo(int tag) override {
    event("cast", tag);
    return FaderControl::castTo(tag);
  }
};
class WrongControl final : public Control {
public:
  explicit WrongControl(int tag) : Control(tag) {}
  void *castTo(int tag) override {
    event("cast", tag);
    return Control::castTo(tag);
  }
};
class TouchParameter final : public Core::Portable::NumericParam {
public:
  explicit TouchParameter(const Core::Portable::ParamInfo &info)
      : NumericParam(info) {}
  void beginEdit() override {
    event("touch", 1);
    Core::Portable::NumericParam::beginEdit();
    actionMutation();
  }
  void endEdit() override {
    event("touch", 0);
    Core::Portable::NumericParam::endEdit();
    actionMutation();
  }
};
class Listener final : public ControlRegistrar::Delegate {
  int id_;
  void notify(const ControlRegistrar &reg, int index, int value, bool typed) {
    assert(&reg == active);
    event("notify", id_, index, value, int(typed));
    if (current.listenerMutate && ++notifications == 1) {
      state->delegates = secondBuffer->data();
      state->delegateCount = 0;
      (*firstBuffer)[1] = (*firstBuffer)[3];
      (*secondBuffer)[1] = (*firstBuffer)[3];
    }
  }

public:
  explicit Listener(int id) : id_(id) {}
  void potChanged(const ControlRegistrar &r, int i, int v,
                  PotControl *p) override {
    notify(r, i, v, p != nullptr);
  }
  void encoderChanged(const ControlRegistrar &r, int i, int v,
                      EncoderControl *p) {
    notify(r, i, v, p != nullptr);
  }
  void faderStatusChanged(const ControlRegistrar &r, int i, unsigned char v,
                          FaderControl *p) {
    notify(r, i, v, p != nullptr);
  }
};
static int mapGroup(void *, int type) {
  event("map", type);
  Presonus::Surface::PanelRegistrar real;
  int actual = real.mapGroupIdToControlType(
      static_cast<ControlRegistrar::ControlType>(type));
  return current.mapping < 0 ? -1 : actual;
}
extern "C" Control *
__real__ZNK8Presonus5Panel12ControlGroup5byTagEi(const ControlGroup *, int);
extern "C" Control *
__wrap__ZNK8Presonus5Panel12ControlGroup5byTagEi(const ControlGroup *group,
                                                 int tag) {
  event("find", current.method == "encoder" ? 13
                : current.method == "pot"   ? 16
                                            : 100);
  event("tag", tag);
  return __real__ZNK8Presonus5Panel12ControlGroup5byTagEi(group, tag);
}
static ControlGroup *lookup(void *context, int group) {
  event("find", group);
  return static_cast<ControlGroup *>(context);
}
static int tagOf(void *, const Control *control) {
  return presonus::panel::ControlAccess::tag(*const_cast<Control *>(control));
}
int main(int argc, char **argv) {
  assert(argc == 2);
  std::ifstream input(argv[1]);
  assert(input);
  presonus::panel_binding::ControlGroupState storage;
  storage.tagOf = tagOf;
  ControlGroup group(storage);
  presonus::panel_binding::RegistrarInputState binding;
  binding.context = &group;
  binding.mapGroup = mapGroup;
  binding.encoderChanged = [](auto *d, const auto &r, int i, int v, auto *p) {
    static_cast<Listener *>(d)->encoderChanged(r, i, v, p);
  };
  binding.potChanged = [](auto *d, const auto &r, int i, int v, auto *p) {
    static_cast<Listener *>(d)->potChanged(r, i, v, p);
  };
  binding.faderStatusChanged = [](auto *d, const auto &r, int i,
                                  unsigned char v, auto *p) {
    static_cast<Listener *>(d)->faderStatusChanged(r, i, v, p);
  };
  state = &binding;
  presonus::panel_binding::RegistrarGroupRegistry registry;
  ControlRegistrar registrar(registry);
  registrar.bindInput(binding);
  active = &registrar;
  CaptureEncoder encoder(0);
  CapturePot pot(0);
  CaptureFader fader(0);
  WrongControl wrong(0);
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.minValue = 0;
  info.maxValue = 1;
  TouchParameter parameter(info);
  fader.setParameter(&parameter, 0);
  Listener a(0), b(1), c(2), d(3);
  std::array<ControlRegistrar::Delegate *, 4> listeners{}, other{};
  firstBuffer = &listeners;
  secondBuffer = &other;
  std::string expected;
  unsigned cases = 0;
  while (input >> current.method >> current.index >> current.value >>
         current.mapping >> current.control >> current.cast >>
         current.listeners >> current.typedMutate >> current.listenerMutate >>
         current.callback >> current.seed >> expected) {
    capturing = false;
    listeners = {&a, &b, &c, &d};
    other = {&c, &b, &c, &b};
    binding.delegates = listeners.data();
    binding.delegateCount = static_cast<std::uint32_t>(current.listeners);
    ControlGroup actualGroup(current.method == "encoder" ? 13
                             : current.method == "pot"   ? 16
                                                         : 100,
                             0);
    registry.groups.removeAll();
    registry.groups.add(&actualGroup);
    Control *control =
        current.cast
            ? (current.method == "encoder" ? static_cast<Control *>(&encoder)
               : current.method == "pot"   ? static_cast<Control *>(&pot)
                                           : static_cast<Control *>(&fader))
            : static_cast<Control *>(&wrong);
    presonus::panel::ControlAccess::tag(*control) = current.index;
    if (current.control)
      assert(presonus::panel_binding::ControlGroupAccess::addBorrowed(
          actualGroup, control));
    trace.clear();
    notifications = 0;
    capturing = true;
    if (current.method == "encoder")
      registrar.handleEncoder(current.index, current.value);
    else if (current.method == "pot")
      registrar.handlePot(current.index, current.value);
    else
      registrar.handleFaderStatus(current.index,
                                  static_cast<unsigned char>(current.value));
    capturing = false;
    std::string actual;
    for (const auto &e : trace) {
      if (!actual.empty())
        actual += ',';
      actual += e;
    }
    if (actual != expected) {
      std::cerr << cases << " expected=" << expected << " actual=" << actual
                << '\n';
      return 2;
    }
    ++cases;
  }
  assert(input.eof() && cases == 3072);
  fader.setParameter(nullptr, 0);
  std::cout << "PASS3072 "
               "actual_group_typed_controls_CCL_parameter_and_listener_order\n";
}
