#include "presonus/noaa/ucnet_handler.hpp"

namespace presonus::noaa {
UCNetHandlerOwnedState::UCNetHandlerOwnedState()
    : view{incoming, {}, {}, nullptr, nullptr, 0, 0, 0, &outgoing, 0} {}

UCNetHandlerOwnedState::UCNetHandlerOwnedState(
    Presonus::UC::INetworkManager &network,
    presonus::dice::ResponseServices &clock, bool createEndpoint)
    : endpoint(createEndpoint ? std::make_unique<Presonus::UC::DiceEndPoint>(
                                    incoming, outgoing)
                              : nullptr),
      channel(endpoint ? std::optional<presonus::noaa::UCNetEndpointChannel>(
                             std::in_place, *endpoint, incoming)
                       : std::nullopt),
      view{incoming, network, clock, nullptr,   channel ? &*channel : nullptr,
           0,        0,       0,     &outgoing, 0} {}
} // namespace presonus::noaa

namespace Presonus::NOAA {
TCardUCNetHandler::TCardUCNetHandler()
    : owned_(std::make_unique<presonus::noaa::UCNetHandlerOwnedState>()),
      state_(owned_->view) {
  // Registration intentionally survives any later failure, matching native.
  TCardSPI::instance().registerReceiver(this);
  Presonus::UC::DataPacketFactory<200>::instance().initializeReusablePool();
  owned_->endpoint = std::make_unique<Presonus::UC::DiceEndPoint>(
      owned_->incoming, owned_->outgoing);
  owned_->channel.emplace(*owned_->endpoint, owned_->incoming);
  state_.channel = &*owned_->channel;
}

TCardUCNetHandler::TCardUCNetHandler(presonus::noaa::UCNetHandlerOwnedSetupTag,
                                     Presonus::UC::INetworkManager &network,
                                     presonus::dice::ResponseServices &clock,
                                     bool createEndpoint)
    : owned_(std::make_unique<presonus::noaa::UCNetHandlerOwnedState>(
          network, clock, createEndpoint)),
      state_(owned_->view) {}

TCardUCNetHandler::~TCardUCNetHandler() noexcept(false) {
  if (owned_) {
    // Real CCL Singleton provider includes the original lazy creation path.
    // The native exceptional path skips endpoint deletion but destroys both
    // queues. Preserve that application behavior, including its retained
    // endpoint, rather than silently substituting stronger RAII cleanup.
    try {
      TCardSPI::instance().unRegisterReceiver(this);
    } catch (...) {
      owned_->endpoint.release();
      throw;
    }
  } else if (auto *spi = presonus::noaa::SpiServiceAccess::singleton()) {
    // Explicit borrowed compatibility mode is outside original equivalence:
    // never create a hardware service merely to destroy a borrowed view.
    spi->unRegisterReceiver(this);
  }
  // owned_ performs actual endpoint deletion, then outgoing/incoming queue
  // destructors. Compiler D0 deletes this; D1/D2 do not. No synthetic events.
}
} // namespace Presonus::NOAA
