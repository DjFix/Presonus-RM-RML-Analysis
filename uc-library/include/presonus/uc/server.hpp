#pragma once
#include "core/public/corestringbuffer.h"
#include "presonus/uc/server_registrar.hpp"
#include <array>
#include <cstdint>
#include <memory>

namespace Presonus::UC {
// Independent value composition of measured descriptor values. This is not an
// original field declaration, object layout or ARM ABI assertion. word9 has no
// inferred semantic name: LocalServer exports its ID there; RemoteServer stores
// that same descriptor word separately and does not overwrite its common ID.
struct DiscoveryDescriptor {
  ServerInfo info{};
  std::array<const char *, 2> addresses{};
  std::array<std::uint16_t, 2> ports{};
  std::uint32_t word9 = 0;
};
} // namespace Presonus::UC
namespace presonus::uc {
struct ServerSourcePortTag {};
struct ServerState {
  std::array<Core::CStringBuffer<64>, 4> strings;
  std::uint32_t flags = 0;
  std::uint32_t identifierBits = 0;
  // Independent source-port storage for the callback-observed LocalServer
  // byte at original ARM +296. No original field name/layout/ctor claim.
  std::uint8_t localRegistrationByte = 0;
  // Opaque initialized word observed at native +0x10c. Independent storage;
  // no original private declaration or meaning is inferred.
  std::uint32_t opaqueInitializedWord = 0;
};
struct RemoteServerState {
  ServerState common;
  std::array<Core::CStringBuffer<256>, 2> addresses;
  std::array<std::uint16_t, 2> ports{};
  std::uint32_t descriptorWord9 = 0;
  // Native +0x32c is cleared by both remote constructors. Meaning unresolved.
  std::uint8_t opaqueInitializedByte = 0;
};
} // namespace presonus::uc
namespace Presonus::UC {
class LocalServer;
class RemoteServer;
// Portable owning and borrowed domains; no original private layout or ARM ABI.
class Server {
public:
  virtual ~Server();
  virtual int getType() const = 0;
  // Independent initialized storage corresponding to observed +0x110 cleanup.
  // Native resize uses Vector<int>; uint32_t remains the independent storage
  // API. Constructor validation covers empty/default state, not element ABI.
  Core::Vector<std::uint32_t> &sourcePortStorage() { return storage_; }
  const presonus::uc::ServerState &sourcePortState() const { return state_; }
  void getInfo(ServerInfo &) const;
  void setInfo(const ServerInfo &);

protected:
  friend class NetworkManager;
  Server(presonus::uc::ServerSourcePortTag, presonus::uc::ServerState &state)
      : state_(state) {}
  Server();
  std::unique_ptr<presonus::uc::ServerState> ownedState_;
  Core::Vector<std::uint32_t> storage_;
  presonus::uc::ServerState &state_;
};
class LocalServer : public Server {
public:
  LocalServer(int identifier, IEventHandler *, const ServerInfo &);
  LocalServer(presonus::uc::ServerSourcePortTag tag,
              presonus::uc::ServerState &state)
      : Server(tag, state) {}
  int getType() const override;
  static LocalServer *cast(Server *);
  void getDescription(DiscoveryDescriptor &) const;
  IEventHandler *sourcePortHandler() const { return handler_; }

private:
  // Borrowed handler identity in the portable object.
  IEventHandler *handler_ = nullptr;
};
class RemoteServer : public Server {
public:
  // Owning source-port constructor; original private layout/ARM ABI excluded.
  RemoteServer();
  ~RemoteServer() override;
  RemoteServer(presonus::uc::ServerSourcePortTag tag,
               presonus::uc::RemoteServerState &state)
      : Server(tag, state.common), remote_(state) {}
  int getType() const override;
  static RemoteServer *cast(Server *);
  void setDescription(const DiscoveryDescriptor &);
  const presonus::uc::RemoteServerState &sourcePortRemoteState() const {
    return remote_;
  }

private:
  friend class NetworkManager;
  explicit RemoteServer(std::unique_ptr<presonus::uc::RemoteServerState>);
  std::unique_ptr<presonus::uc::RemoteServerState> ownedRemote_;
  presonus::uc::RemoteServerState &remote_;
};
} // namespace Presonus::UC
