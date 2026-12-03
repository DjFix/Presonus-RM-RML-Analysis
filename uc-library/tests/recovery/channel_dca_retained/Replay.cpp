#include "presonus/LinkableComponent.hpp"
#include "presonus/mixer/ChannelDCAComponent.hpp"
#include "presonus/mixer/DCALevelHandler.hpp"
#include "presonus/mixer/FilterGroupComponent.hpp"

#include <array>
#include <cstdlib>
#include <iostream>
#include <memory>
#include <string>

using namespace Core::Portable;
using namespace Presonus;
using namespace Presonus::Mixer;

namespace {
constexpr int count = 3;
constexpr int mainTag = 17;
constexpr int missingTag = 19;
constexpr int targetGain = 4;
constexpr int existingGain = 2;

class Boundary final : public linkable_port::Boundary {
public:
  LinkableComponent *query(LinkableComponent &, std::uint32_t) override {
    std::abort();
  }
  void remove(LinkableComponent &) override { std::abort(); }
  void set(LinkableComponent &, LinkableComponent &, bool) override {
    std::abort();
  }
  void master(LinkableComponent &, LinkableComponent &) override {
    std::abort();
  }
};

class Observer final : public ParamObserverBase {
public:
  Observer(int id, linkable_port::State &state, bool toggle)
      : id_(id), state_(state), toggle_(toggle) {}

  void paramChanged(Parameter *, int message) override {
    std::cout << "observe " << id_ << ' ' << message << '\n';
    if (toggle_ && message == Parameter::kChanged)
      state_.slave = state_.slave ? 0 : 1;
  }

private:
  int id_;
  linkable_port::State &state_;
  bool toggle_;
};

template <typename Member, class Tag, Member member> struct ObserveMember {
  friend Member memberPointer(Tag) { return member; }
};
struct RosterField {
  friend Core::Vector<Parameter *> DCALevelHandler::*memberPointer(RosterField);
};
template struct ObserveMember<Core::Vector<Parameter *> DCALevelHandler::*,
                              RosterField, &DCALevelHandler::masters_>;
} // namespace

int main(int argc, char **argv) {
  const std::string mode(argc >= 2 ? argv[1] : "");
  if (mode == "lifecycle") {
    int destroyedHandlers = 0, destroyedChildren = 0;
    struct Handler final : DCALevelHandler {
      int &destroyed;
      Handler(Parameter *level, Parameter *trim, int &count)
          : DCALevelHandler(level, trim, mainTag), destroyed(count) {}
      ~Handler() override { ++destroyed; }
    };
    struct Child final : Component {
      int &destroyed;
      explicit Child(int &count) : Component("owned child"), destroyed(count) {}
      ~Child() override { ++destroyed; }
    };
    linkable_port::State state;
    Boundary boundary;
    LinkableComponent link(state, boundary);
    const ParamInfo info{ParamInfo::kFloat, 0, "level", -100.f, 100.f};
    NumericParam level(info), trim(info);
    {
      Handler borrowed(&level, &trim, destroyedHandlers);
      {
        ChannelDCAComponent channel(
            ChannelDCAComponent::SourcePortConstruction{}, link);
        channel.sourcePortHandlers().add(&borrowed);
        channel.addChild(new Child(destroyedChildren));
      }
      if (destroyedHandlers != 0 || destroyedChildren != 1)
        return EXIT_FAILURE;
      borrowed.onDCAChange(false);
      link.isLinkSlave();
    }
    if (destroyedHandlers != 1 || destroyedChildren != 1)
      return EXIT_FAILURE;
    std::cout << "portable cleanup: borrowed handler/link survive; owned child "
                 "destroyed once\n";
    return EXIT_SUCCESS;
  }
  if (mode == "provider-set" && argc == 7) {
    const int id = std::stoi(argv[2]);
    const float previous = std::stof(argv[3]);
    const float proposed = std::stof(argv[4]);
    linkable_port::State state;
    state.slave = std::stoi(argv[5]);
    const bool toggle = std::stoi(argv[6]) != 0;
    const ParamInfo info{ParamInfo::kFloat, 0, "level", -100.f, 100.f};
    NumericParam level(info);
    level.setValueFast(previous);
    Observer observer(id, state, toggle);
    level.setController(&observer);
    level.addObserver(&observer);
    level.setValue(proposed, true);
    std::cout << "result " << level.getValue() << ' '
              << static_cast<int>(state.slave) << '\n';
    level.removeObserver(&observer);
    return EXIT_SUCCESS;
  }
  if (argc != 9)
    return EXIT_FAILURE;
  const int handlerCount = std::stoi(argv[2]);
  const int index = std::stoi(argv[3]);
  const int shape = std::stoi(argv[4]);
  const int flags = std::stoi(argv[6]);
  const bool toggle = std::stoi(argv[7]) != 0;
  const int sentinel = std::stoi(argv[8]);
  linkable_port::State state;
  state.slave = std::stoi(argv[5]);
  Boundary boundary;
  LinkableComponent link(state, boundary);
  ChannelDCAComponent channel(ChannelDCAComponent::SourcePortConstruction{},
                              link);
  const ParamInfo targetInfo{
      ParamInfo::kFloat, mainTag, "target", -100.f, 100.f, targetGain};
  const ParamInfo existingInfo{
      ParamInfo::kFloat, mainTag, "existing", -100.f, 100.f, existingGain};
  const ParamInfo secondaryInfo{
      ParamInfo::kFloat, missingTag, "secondary", -100.f, 100.f, -3.f};
  FilterGroupComponent target(FilterGroupComponent::SourcePortConstruction{});
  FilterGroupComponent existing(FilterGroupComponent::SourcePortConstruction{});
  target.addParameters(&targetInfo, 1);
  existing.addParameters(&existingInfo, 1);
  existing.addParameters(&secondaryInfo, 1);
  auto *targetParameter = target.getParameterByTag(mainTag);
  static_cast<NumericParam *>(targetParameter)->setValueFast(targetGain);
  static_cast<NumericParam *>(existing.getParameterByTag(mainTag))
      ->setValueFast(existingGain);
  static_cast<NumericParam *>(existing.getParameterByTag(missingTag))
      ->setValueFast(-3.f);
  if (mode == "provider-init") {
    std::cout << targetParameter->getValue() << ' '
              << existing.getParameterByTag(mainTag)->getValue() << ' '
              << existing.getParameterByTag(missingTag)->getValue() << ' '
              << (target.getParameterByTag(missingTag) == nullptr) << '\n';
    return EXIT_SUCCESS;
  }

  std::array<ParamInfo, count> infos;
  std::array<std::unique_ptr<NumericParam>, count> levels, trims;
  std::array<std::unique_ptr<Observer>, count> observers;
  std::array<std::unique_ptr<DCALevelHandler>, count> handlers;
  for (int i = 0; i < count; ++i) {
    infos[i] = {ParamInfo::kFloat, 0, "level", -100.f, 100.f};
    infos[i].flags = flags & (1 << i) ? ParamInfo::kLinkable : 0;
    levels[i] = std::make_unique<NumericParam>(infos[i]);
    trims[i] = std::make_unique<NumericParam>(infos[i]);
    levels[i]->setValueFast(static_cast<float>(10 + i));
    handlers[i] = std::make_unique<DCALevelHandler>(
        levels[i].get(), trims[i].get(), i == 2 ? missingTag : mainTag);
    trims[i]->setValueFast(static_cast<float>(i - 2));
    if (shape != 0)
      handlers[i]->addDCAMaster(&existing);
    if (shape == 2)
      handlers[i]->addDCAMaster(&target);
    observers[i] = std::make_unique<Observer>(i, state, toggle && i == 0);
    levels[i]->setController(observers[i].get());
    levels[i]->addObserver(observers[i].get());
  }
  for (int i = 0; i < handlerCount; ++i)
    channel.sourcePortHandlers().add(shape == 3 && i == 1 ? nullptr
                                                          : handlers[i].get());

  auto &error = channel.sourcePortHandlers().getError();
  std::cout << "sentinel " << (error == nullptr) << '\n';
  if (sentinel >= 0)
    error = handlers[sentinel].get();
  if (mode == "add")
    channel.addDCAMaster(&target);
  else if (mode == "remove")
    channel.removeDCAMaster(&target);
  else if (mode == "change")
    channel.onDCAChange(index);
  else
    return EXIT_FAILURE;
  error = nullptr;

  std::cout << "slave " << static_cast<int>(state.slave) << '\n';
  for (int i = 0; i < count; ++i) {
    const auto &roster = handlers[i].get()->*memberPointer(RosterField{});
    std::cout << "state " << i << ' ' << levels[i]->getValue() << ' '
              << trims[i]->getValue() << ' ' << roster.count();
    for (int j = 0; j < roster.count(); ++j) {
      if (roster.at(j) == targetParameter)
        std::cout << " target";
      else if (roster.at(j) ==
               existing.getParameterByTag(i == 2 ? missingTag : mainTag))
        std::cout << " existing";
      else
        return EXIT_FAILURE;
    }
    std::cout << '\n';
    levels[i]->removeObserver(observers[i].get());
  }
}
