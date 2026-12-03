#include "presonus/uc/midi_endpoint.hpp"
#include "presonus/uc/server.hpp"
#include <array>
#include <iomanip>
#include <iostream>
#include <memory>
#include <string>

using namespace Presonus::UC;

class TestEndpoint final : public MidiEndpoint {
  int getType() const override { return 0; }
  void onConnect(MidiConnection *, bool) override {}
};

class BorrowedRoster {
public:
  explicit BorrowedRoster(presonus::uc::ServerRegistrarState &state)
      : state_(state) {}
  ~BorrowedRoster() {
    state_.remoteServers.removeAll();
    state_.localServers.removeAll();
    state_.allServerViews.removeAll();
  }

private:
  presonus::uc::ServerRegistrarState &state_;
};

struct InputMetadata {
  std::array<std::string, 4> strings;
  ServerInfo info;

  bool read() {
    if (!(std::cin >> info.flags))
      return false;
    for (unsigned index = 0; index < strings.size(); ++index) {
      if (!(std::cin >> std::quoted(strings[index])))
        return false;
      info.strings[index] = strings[index].c_str();
    }
    return true;
  }
};

int main() {
  int requested, distractor;
  unsigned size;
  if (!(std::cin >> requested >> distractor >> size))
    return 1;
  InputMetadata initial;
  if (!initial.read())
    return 2;
  initial.info.originalDescriptorSize = size;

  std::array<presonus::uc::ServerState, 2> localStates;
  std::array<presonus::uc::RemoteServerState, 2> remoteStates;
  std::array<presonus::uc::AvailableServerView, 4> views{};
  std::array<std::unique_ptr<Server>, 4> servers;
  auto &registrar = ServerRegistrar::instance();
  auto &state = registrar.sourcePortState();
  BorrowedRoster cleanup(state);
  for (unsigned index = 0; index < views.size(); ++index) {
    auto &view = views[index];
    int roster;
    InputMetadata metadata;
    if (!(std::cin >> view.identifier >> roster) || !metadata.read())
      return 3;
    if (index < localStates.size()) {
      auto object = std::make_unique<LocalServer>(
          presonus::uc::ServerSourcePortTag{}, localStates[index]);
      view.localIdentity = object.get();
      servers[index] = std::move(object);
    } else {
      servers[index] = std::make_unique<RemoteServer>(
          presonus::uc::ServerSourcePortTag{},
          remoteStates[index - localStates.size()]);
    }
    view.identity = servers[index].get();
    view.identity->setInfo(metadata.info);
    if (roster && !state.allServerViews.add(&view))
      return 4;
    if (roster == 1)
      registrar.add(view.localIdentity);
    else if (roster == 2)
      registrar.add(RemoteServer::cast(view.identity));
  }

  TestEndpoint endpoint;
  presonus::uc::MidiEndpointAccess::setInfo(endpoint, requested, distractor,
                                            "endpoint", "other");
  ServerInfo observed = initial.info;
  const bool found = endpoint.getServerInfo(observed);
  int selected = -1;
  if (found) {
    for (unsigned index = 0; index < views.size(); ++index) {
      ServerInfo candidate;
      views[index].identity->getInfo(candidate);
      if (observed.strings == candidate.strings)
        selected = static_cast<int>(index);
    }
  }
  const bool identityMatches =
      found ? selected >= 0 : observed.strings == initial.info.strings;
  std::cout << found << ' ' << selected << ' '
            << observed.originalDescriptorSize << ' ' << observed.flags;
  for (const auto *value : observed.strings)
    std::cout << ' ' << std::quoted(value);
  std::cout << '\n';

  return identityMatches ? 0 : 5;
}
