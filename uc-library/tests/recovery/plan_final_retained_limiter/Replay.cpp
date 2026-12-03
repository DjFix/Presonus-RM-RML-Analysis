#include "presonus/dsp/ControllerInfo.hpp"
#include "presonus/dsp/LimiterController.hpp"
#include "presonus/mixer/AudioComponent.hpp"
#include "presonus/mixer/LimiterComponent.hpp"

#include <array>
#include <bit>
#include <cassert>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <new>
#include <string_view>

using Core::Portable::Component;
using Core::Portable::Parameter;
using Core::Portable::ParamInfo;
using Presonus::DspComponent;
using Presonus::Dsp::LimiterController;
using Presonus::Mixer::LimiterComponent;

namespace {
const void *controllerAddress = nullptr;
std::array<const void *, 3> parameters{};
unsigned releases = 0;
unsigned controllerDeletions = 0;
unsigned parameterDeletions = 0;
bool synced = false;
bool feedbackDisabled = false;
bool emitConstruction = false;

struct Handler final : Core::IPropertyHandler {
  void setProperty(const Core::Property &) override { assert(false); }
  void getProperty(Core::Property &) override { assert(false); }
  void release() override {
    ++releases;
    std::cout << "handler_release\n";
    delete this;
  }
};

struct Derived final : LimiterComponent {
  using LimiterComponent::LimiterComponent;
};

void deallocation(void *pointer) {
  if (pointer == controllerAddress && pointer) {
    assert(releases == 1);
    controllerAddress = nullptr;
    ++controllerDeletions;
    std::cout << "controller_delete\n";
  }
  for (auto &parameter : parameters) {
    if (parameter == pointer && pointer) {
      assert(controllerDeletions == 1);
      parameter = nullptr;
      ++parameterDeletions;
      if (parameterDeletions == parameters.size())
        std::cout << "core_cleanup " << parameterDeletions << '\n';
    }
  }
}

void printTable(const ParamInfo *infos, int count) {
  for (int i = 0; i < count; ++i) {
    const auto &row = infos[i];
    std::cout << "record " << row.type << ' ' << row.tag << ' '
              << std::quoted(row.name);
    for (const float word : {row.minValue, row.maxValue, row.midValue,
                             row.defaultValue, row.deltaValue})
      std::cout << ' ' << std::bit_cast<std::uint32_t>(word);
    std::cout << ' ' << row.flags;
    for (const char *value :
         {row.unitName, row.curveName,
          row.stringList ? "unexpected-string-list" : nullptr, row.title,
          row.shortTitle})
      std::cout << ' ' << std::quoted(value ? value : "~");
    std::cout << '\n';
  }
}

template <typename ComponentType> void run(int controllerId, int channel) {
  alignas(ComponentType) std::byte storage[sizeof(ComponentType)];
  auto *handler = new Handler;
  auto *limiter = ::new (storage)
      ComponentType("limiter-replay", handler, controllerId, channel);
  auto *audio = limiter->sourceAudio();
  assert(audio);
  auto &component = audio->coreComponent();
  assert(std::string_view(component.getName()) == "limiter-replay");
  assert(component.countParameters() == 3 && audio->parameters().size() == 3);
  assert(audio->readoutCount() == 0 && releases == 0);
  auto *controller = static_cast<LimiterController *>(audio->getController());
  assert(controllerAddress == controller);
  assert(controller->sourceState().constructorId == controllerId);
  assert(controller->sourceState().word04 == static_cast<unsigned>(channel));
  assert(controller->sourceState().target == handler);
  assert(controller->getNumParameters() == 3);
  std::cout << "state " << audio->readoutCount();
  for (int tag = 0; tag < 3; ++tag) {
    auto *parameter = component.getParameterByTag(tag);
    assert(parameter == component.getParameterAt(tag));
    assert(parameter == audio->parameters()[tag] &&
           parameters[tag] == parameter);
    assert(parameter->getController() ==
           static_cast<Core::Portable::IParamObserver *>(&component));
    assert(!parameter->isOwnInfo());
    auto value = parameter->getValue();
    assert(value == controller->getValue(tag));
    std::cout << ' ' << std::bit_cast<std::uint32_t>(value);
  }
  std::cout << '\n';
  controller->portableLimiterState().reductionAmplitude = 0.25f;
  audio->syncReadouts();
  assert(component.getParameterByTag(2)->getValue() == 0.f);
  limiter->~ComponentType();
  assert(releases == 1 && controllerDeletions == 1 && parameterDeletions == 3);
  assert(!controllerAddress);
}
} // namespace

#define WRAPPED(name, mangled)                                                 \
  extern "C" decltype(name) name asm("__wrap_" mangled)
#define REAL(name, mangled)                                                    \
  extern "C" decltype(name) name asm("__real_" mangled)

extern "C" void controllerCtor(LimiterController *, int);
extern "C" void realControllerCtor(LimiterController *, int);
WRAPPED(controllerCtor, "_ZN8Presonus3Dsp17LimiterControllerC1Ei");
REAL(realControllerCtor, "_ZN8Presonus3Dsp17LimiterControllerC1Ei");
void controllerCtor(LimiterController *self, int id) {
  realControllerCtor(self, id);
  assert(self->sourceState().constructorId == id);
  assert(controllerAddress == nullptr);
  controllerAddress = self;
  if (emitConstruction)
    std::cout << "controller " << id << '\n';
}

extern "C" void addParameters(Component *, const ParamInfo *, int, bool);
extern "C" void realAddParameters(Component *, const ParamInfo *, int, bool);
WRAPPED(addParameters,
        "_ZN4Core8Portable9Component13addParametersEPKNS0_9ParamInfoEib");
REAL(realAddParameters,
     "_ZN4Core8Portable9Component13addParametersEPKNS0_9ParamInfoEib");
void addParameters(Component *self, const ParamInfo *infos, int count,
                   bool own) {
  assert(count == 3 && !own);
  if (emitConstruction) {
    std::cout << "add " << count << '\n';
    printTable(infos, count);
  }
  realAddParameters(self, infos, count, own);
  assert(self->countParameters() == count);
  for (int i = 0; i < count; ++i)
    parameters[i] = self->getParameterAt(i);
}

extern "C" void syncValues(DspComponent *, bool);
extern "C" void realSyncValues(DspComponent *, bool);
WRAPPED(syncValues, "_ZN8Presonus12DspComponent10syncValuesEb");
REAL(realSyncValues, "_ZN8Presonus12DspComponent10syncValuesEb");
void syncValues(DspComponent *self, bool build) {
  assert(build && !synced && !feedbackDisabled);
  realSyncValues(self, build);
  synced = true;
  assert(self->readoutCount() == 1 && self->parameters().size() == 3);
  if (emitConstruction)
    std::cout << "sync " << self->parameters().size() << ' '
              << self->readoutCount() << '\n';
}

extern "C" void feedback(Parameter *, bool);
extern "C" void realFeedback(Parameter *, bool);
WRAPPED(feedback, "_ZN4Core8Portable9Parameter17setFeedbackNeededEb");
REAL(realFeedback, "_ZN4Core8Portable9Parameter17setFeedbackNeededEb");
void feedback(Parameter *param, bool need) {
  realFeedback(param, need);
  if (!synced)
    return;
  assert(!feedbackDisabled && !need && param == parameters[2]);
  feedbackDisabled = true;
  if (emitConstruction)
    std::cout << "feedback " << param->getTag() << '\n';
}

extern "C" bool removeReadout(DspComponent *, Parameter *);
extern "C" bool realRemoveReadout(DspComponent *, Parameter *);
WRAPPED(
    removeReadout,
    "_ZN8Presonus12DspComponent13removeReadoutEPN4Core8Portable9ParameterE");
REAL(realRemoveReadout,
     "_ZN8Presonus12DspComponent13removeReadoutEPN4Core8Portable9ParameterE");
bool removeReadout(DspComponent *self, Parameter *param) {
  assert(feedbackDisabled && param == parameters[2] &&
         self->readoutCount() == 1);
  const bool removed = realRemoveReadout(self, param);
  assert(removed && self->readoutCount() == 0);
  if (emitConstruction)
    std::cout << "remove " << param->getTag() << '\n';
  return removed;
}

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPv(void *pointer) {
  deallocation(pointer);
  __real__ZdlPv(pointer);
}
extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  deallocation(pointer);
  __real__ZdlPvm(pointer, size);
}

int main(int argc, char **argv) {
  assert(argc == 2);
  const std::string_view mode = argv[1];
  emitConstruction = mode != "d1";
  int controllerId, channel;
  while (std::cin >> controllerId >> channel) {
    synced = feedbackDisabled = false;
    releases = controllerDeletions = parameterDeletions = 0;
    if (mode == "c2")
      run<Derived>(controllerId, channel);
    else
      run<LimiterComponent>(controllerId, channel);
    std::cout << "end\n";
  }
}
