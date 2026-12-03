#include "presonus/DAWClientComponent.hpp"
#include "presonus/IDAWTimeInfo.hpp"
#include "presonus/uc/message_attributes.hpp"
#include <cstring>
#include <stdexcept>
namespace Presonus {
DAWClientComponent::DAWClientComponent(
    const char *name, presonus::dawclient::OwnedLifecycleTag,
    std::unique_ptr<UC::ClientImplementation> implementation)
    : ClientRootComponent(ClientRootComponent::SourcePortOwnedImplementation{},
                          name, std::move(implementation)),
      ownedLifecycle_(true) {
  if (timeInfoFactory_) {
    ownedTimeInfo_.reset(timeInfoFactory_->createTimeInfo());
    timeInfo_ = ownedTimeInfo_.get();
    if (timeInfo_)
      timeInfo_->init(this);
  }
}
DAWClientComponent::CommandCategory::~CommandCategory() {
  for (int i = 0, count = commands.count(); i < count; ++i)
    delete commands.at(i);
}
void DAWClientComponent::clearOwnedCategories() {
  for (int i = 0, count = ownedCategories_.count(); i < count; ++i)
    delete ownedCategories_.at(i);
  ownedCategories_.resize(0);
}
DAWClientComponent::~DAWClientComponent() {
  // The old partial borrowed construction remains an independent adapter.
  // Only the explicit production lifecycle constructor enables native teardown.
  if (ownedLifecycle_) {
    for (int i = 0, count = observers_.count(); i < count; ++i)
      observers_.at(i)->destroyed(*this);
    ownedTimeInfo_.reset();
    clearOwnedCategories();
  }
}
void DAWClientComponent::receiveSourcePortCommands(
    const UC::MessageAttributes &message) {
  if (!ownedLifecycle_)
    throw std::logic_error("owned command intake requires owned lifecycle");
  const auto *id = message.getID();
  if (!id || std::strcmp(id, "AdviseCommands") != 0)
    throw std::invalid_argument("expected AdviseCommands");
  clearOwnedCategories();
  const auto *categories = message.getQueue("categories");
  if (!categories)
    return;
  const auto &values = categories->getValues();
  for (int i = 0, count = values.count(); i < count; ++i) {
    const auto *value = values.at(i);
    const auto *attributes = value ? value->getAttributes() : nullptr;
    if (!attributes)
      continue;
    auto category = std::make_unique<CommandCategory>();
    category->displayName = attributes->getString("displayName");
    auto *entry = category.get();
    if (!ownedCategories_.add(entry))
      throw std::bad_alloc();
    category.release();
    const auto *commands = attributes->getQueue("commands");
    if (!commands)
      continue;
    const auto &items = commands->getValues();
    for (int j = 0, total = items.count(); j < total; ++j) {
      const auto *item = items.at(j);
      const auto *fields = item ? item->getAttributes() : nullptr;
      if (!fields)
        continue;
      auto command = std::make_unique<CommandDescription>();
      command->name = fields->getString("name");
      command->category = fields->getString("category");
      command->displayCategory = fields->getString("displayCategory");
      command->displayName = fields->getString("displayName");
      if (!entry->commands.add(command.get()))
        throw std::bad_alloc();
      command.release();
    }
  }
}
} // namespace Presonus
