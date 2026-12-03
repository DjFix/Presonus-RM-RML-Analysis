#include "presonus/TargetedComponent.hpp"
#include <cassert>
#include <cstdint>
#include <cstdlib>
#include <iostream>

namespace {
std::uintptr_t receiverAddress;
std::uintptr_t parameterAddress;
int receiverDeletes;
int parameterDeletes;
int childrenDestroyed;
int derivedDestroyed;

struct Child : Core::Portable::Component {
  ~Child() override { ++childrenDestroyed; }
};

struct Observer : Core::Portable::ParamObserverBase {
  int callbacks = 0;

  void paramChanged(Core::Portable::Parameter *param, int message) override {
    assert(reinterpret_cast<std::uintptr_t>(param) == parameterAddress);
    assert(message == Core::Portable::Parameter::kDestroyed);
    ++callbacks;
    param->removeObserver(this);
  }
};

struct Derived : Presonus::TargetedComponent {
  explicit Derived(const char *name) : TargetedComponent(name) {}
  ~Derived() override { ++derivedDestroyed; }
};

void exercise(int childCount) {
  char borrowedName[] = "borrowed-name";
  Core::Portable::ParamInfo info =
      PARAM_TOGGLE(7, "borrowed-param", 0, nullptr, 0);
  Observer observer;
  receiverDeletes = parameterDeletes = childrenDestroyed = derivedDestroyed = 0;
  {
    Derived receiver(borrowedName);
    receiverAddress = reinterpret_cast<std::uintptr_t>(&receiver);
    assert(receiverAddress ==
           reinterpret_cast<std::uintptr_t>(
               static_cast<Presonus::TargetedComponent *>(&receiver)));
    for (int i = 0; i < childCount; ++i)
      receiver.addChild(new Child);
    receiver.addParameters(&info, 1, false);
    auto *param = receiver.getParameterAt(0);
    assert(param != nullptr && param->getName() == info.name);
    parameterAddress = reinterpret_cast<std::uintptr_t>(param);
    param->addObserver(&observer);
  }
  assert(info.tag == 7 && info.name[0] == 'b' && borrowedName[0] == 'b');
  std::cout << childCount << ' ' << childrenDestroyed << ' ' << derivedDestroyed
            << ' ' << observer.callbacks << ' ' << parameterDeletes << ' '
            << receiverDeletes << ' ' << (info.name[0] == 'b') << '\n';
  receiverAddress = parameterAddress = 0;
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);

void recordCompletedDelete(void *pointer) {
  const auto address = reinterpret_cast<std::uintptr_t>(pointer);
  if (address && address == receiverAddress)
    ++receiverDeletes;
  if (address && address == parameterAddress)
    ++parameterDeletes;
}

extern "C" void __wrap__ZdlPv(void *pointer) {
  __real__ZdlPv(pointer);
  recordCompletedDelete(pointer);
}

extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) {
  __real__ZdlPvm(pointer, size);
  recordCompletedDelete(pointer);
}

int main() {
  for (const int count : {0, 1, 4})
    exercise(count);
}
