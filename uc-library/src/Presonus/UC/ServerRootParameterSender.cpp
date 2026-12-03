#include "presonus/uc/ServerRootComponent.hpp"
#include "presonus/uc/network_manager_services.hpp"
#include "presonus/uc/source_default_factory.hpp"
#include <stdexcept>
namespace presonus::uc {
ServerParameterCodecs
ServerParameterCodecs::fromDefaultFactory(Presonus::UC::EventFactory &factory,
                                          BasicConnectionTypedValues &values) {
  using namespace Presonus::UC;
  if (!DefaultFactorySourceAccess::owner(factory))
    throw std::invalid_argument(
        "server parameter sender needs actual default factory");
  return {&DefaultFactoryProvider<ParamValueEventClass>::get(),
          &DefaultFactoryProvider<ParamStringEventClass>::get(),
          &DefaultFactoryProvider<ParamColorEventClass>::get(),
          &DefaultFactoryProvider<ParamRangeEventClass>::get(),
          &DefaultFactoryProvider<ParamStringListEventClass>::get(),
          &values};
}
} // namespace presonus::uc
namespace Presonus::UC {
void ServerRootComponent::bindSourcePortParameterSender(NetworkManager &manager,
                                                        int identifier) {
  if (!ownedImplementation_)
    throw std::logic_error(
        "parameter sender requires an owned root implementation");
  // Factory identity comes from the actual manager state, never an unrelated
  // map.
  parameterCodecs_ = presonus::uc::ServerParameterCodecs::fromDefaultFactory(
      manager.sourcePortEventFactory(), manager.sourcePortTypedValues());
  ownedImplementation_->bindSourcePortSender(
      manager, identifier, this, [](void *p) {
        static_cast<ServerRootComponent *>(p)->networkActivity();
      });
}
} // namespace Presonus::UC
