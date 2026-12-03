#include "presonus/AliasComponent.hpp"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <stdexcept>

using Core::Portable::Component;
using Core::Portable::NumericParam;
using Core::Portable::Parameter;
using Core::Portable::ParamInfo;
using Core::Portable::ParamObserverBase;
using Presonus::AliasComponent;

namespace {
struct Allocation {
  std::uintptr_t address = 0;
  unsigned frees = 0;
};
Allocation watched[4];
unsigned aliasFreesBeforeReceiver = 0;

void track(std::size_t index, const void *p) {
  watched[index] = {reinterpret_cast<std::uintptr_t>(p), 0};
}

void require(bool condition, int line) {
  if (!condition) {
    std::fprintf(stderr, "AliasComponent lifetime mismatch on line %d\n", line);
    std::exit(1);
  }
}

#define REQUIRE(condition) require((condition), __LINE__)

struct Counter : ParamObserverBase {
  unsigned destroyed = 0;
  unsigned changed = 0;

  void paramChanged(Parameter *parameter, int message) override {
    if (message == Parameter::kDestroyed) {
      ++destroyed;
      parameter->removeObserver(this);
    }
    if (message == Parameter::kChanged)
      ++changed;
  }
};

struct Referent : Component {
  using Component::Component;
  Parameter *addParameter() {
    ParamInfo info{};
    info.type = ParamInfo::kInt;
    info.tag = 7;
    info.maxValue = 100;
    std::strcpy(info.name, "Level");
    auto *parameter = new NumericParam(info, true);
    paramList.add(parameter);
    parameter->setValue(17);
    return parameter;
  }
};

struct FinalComponent : AliasComponent {
  using AliasComponent::AliasComponent;

  ~FinalComponent() override {
    REQUIRE(countParameters() == 2);
    REQUIRE(watched[1].frees == 0 && watched[2].frees == 0);
  }
};

void watchAliases(AliasComponent &object, Parameter *referent, Counter &first,
                  Counter &second) {
  REQUIRE(object.countParameters() == 2);
  auto *bound = object.getParameterAt(0);
  REQUIRE(bound->getOriginal() == referent);
  REQUIRE(bound->getValue() == 17 && bound->isOwnInfo());
  bound->addObserver(&first);
  track(1, bound);
  auto *unbound = object.getParameterAt(1);
  REQUIRE(unbound->getOriginal() == nullptr && unbound->isOwnInfo());
  unbound->addObserver(&second);
  track(2, unbound);
}

void addUnbound(AliasComponent &object) {
  const ParamInfo info{ParamInfo::kAlias, 99, "Unbound"};
  object.addParameters(&info, 1, true);
}

// Delete through the provider base's virtual destructor. Exclude inlining to
// retain the independent base-interface call in the host replay.
[[gnu::noinline]] void deleteComponent(Component *object) { delete object; }
} // namespace

void *operator new(std::size_t size) {
  if (void *result = std::malloc(size ? size : 1))
    return result;
  throw std::bad_alloc();
}
void *operator new[](std::size_t size) { return ::operator new(size); }

void operator delete(void *p) noexcept {
  if (p) {
    const auto address = reinterpret_cast<std::uintptr_t>(p);
    for (auto &allocation : watched)
      if (allocation.address == address)
        ++allocation.frees;
    if (watched[0].address == address)
      aliasFreesBeforeReceiver = watched[1].frees + watched[2].frees;
    std::free(p);
  }
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
void operator delete[](void *p) noexcept { ::operator delete(p); }
void operator delete[](void *p, std::size_t) noexcept { ::operator delete(p); }

int main(int argc, char **argv) {
  REQUIRE(argc == 2);
  const int variant = argv[1][0] - '0';
  REQUIRE(variant >= 0 && variant <= 2 && argv[1][1] == '\0');

  Counter first, second, borrowed;
  Referent referent("referent");
  auto *parameter = referent.addParameter();
  parameter->addObserver(&borrowed);
  track(3, parameter);

  if (variant == 0) {
    auto *object = new AliasComponent("alias", referent);
    addUnbound(*object);
    track(0, object);
    watchAliases(*object, parameter, first, second);
    deleteComponent(object);
  } else if (variant == 1) {
    AliasComponent object("alias", referent);
    addUnbound(object);
    track(0, &object);
    watchAliases(object, parameter, first, second);
  } else {
    FinalComponent object("alias", referent);
    addUnbound(object);
    track(0, &object);
    watchAliases(object, parameter, first, second);
  }

  REQUIRE(watched[0].frees == (variant == 0 ? 1U : 0U));
  REQUIRE(aliasFreesBeforeReceiver == (variant == 0 ? 2U : 0U));
  REQUIRE(watched[1].frees == 1 && watched[2].frees == 1);
  REQUIRE(first.destroyed == 1 && second.destroyed == 1);
  REQUIRE(watched[3].frees == 0 && borrowed.destroyed == 0);
  REQUIRE(referent.countParameters() == 1 &&
          referent.getParameterAt(0) == parameter);
  REQUIRE(parameter->getValue() == 17 && parameter->getTag() == 7);
  const unsigned firstChanges = first.changed;
  parameter->setValue(23);
  REQUIRE(parameter->getValue() == 23 && borrowed.changed == 1);
  REQUIRE(first.changed == firstChanges);
  parameter->removeObserver(&borrowed);

  std::printf(
      "{\"variant\":%d,\"receiver_frees\":%u,\"registered_alias_frees\":%u,"
      "\"borrowed_frees\":%u,\"alias_frees_before_receiver\":%u}\n",
      variant, watched[0].frees, watched[1].frees + watched[2].frees,
      watched[3].frees, aliasFreesBeforeReceiver);
}
