#include "presonus/uc/server.hpp"
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
using namespace Presonus::UC;
struct ServerProbe : Server {
  ServerProbe() : Server() {}
  explicit ServerProbe(presonus::uc::ServerState &s)
      : Server(presonus::uc::ServerSourcePortTag{}, s) {}
  int getType() const override { return -1; }
};
struct RemoteProbe : RemoteServer {
  RemoteProbe() : RemoteServer() {}
};
void construct(bool remote, bool base) {
  auto observe = [](Server &s) {
    const auto &v = s.sourcePortState();
    auto &storage = s.sourcePortStorage();
    for (auto &x : v.strings)
      assert(x.isEmpty());
    assert(v.flags == 0 && v.identifierBits == 0 &&
           v.opaqueInitializedWord == 0);
    assert(storage.count() == 0 && storage.getCapacity() == 0 &&
           storage.getDelta() == 5 && !storage.getItems());
  };
  if (remote) {
    std::unique_ptr<RemoteServer> p =
        base ? std::unique_ptr<RemoteServer>(new RemoteProbe)
             : std::make_unique<RemoteServer>();
    observe(*p);
    auto &r = p->sourcePortRemoteState();
    for (auto &x : r.addresses)
      assert(x.isEmpty());
    assert(r.ports[0] == 0 && r.ports[1] == 0 && r.descriptorWord9 == 0 &&
           r.opaqueInitializedByte == 0);
  } else {
    ServerProbe p;
    observe(p);
  }
  Core::Vector<int> originalProvider;
  Core::Vector<std::uint32_t> portableProvider;
  assert(!originalProvider.getItems() && originalProvider.count() == 0 &&
         originalProvider.getCapacity() == 0 &&
         originalProvider.getDelta() == 5);
  assert(!portableProvider.getItems() && portableProvider.count() == 0 &&
         portableProvider.getCapacity() == 0 &&
         portableProvider.getDelta() == 5);
  std::puts(remote ? "remote-default-state 1 1 0 0 0 0 5"
                   : "server-default-state 1 0 0 0 0 5");
}
void borrowedConstructors() {
  presonus::uc::ServerState s;
  s.flags = 41;
  s.identifierBits = 23;
  s.localRegistrationByte = 91;
  s.opaqueInitializedWord = 67;
  {
    ServerProbe p(s);
    assert(&p.sourcePortState() == &s);
  }
  assert(s.flags == 41 && s.identifierBits == 23 &&
         s.localRegistrationByte == 91 && s.opaqueInitializedWord == 67);
  presonus::uc::RemoteServerState r;
  r.common.flags = 4;
  r.ports = {23, 29};
  r.descriptorWord9 = 77;
  r.opaqueInitializedByte = 99;
  {
    RemoteServer p(presonus::uc::ServerSourcePortTag{}, r);
    assert(&p.sourcePortRemoteState() == &r);
  }
  assert(r.common.flags == 4 && r.ports[0] == 23 && r.ports[1] == 29 &&
         r.descriptorWord9 == 77 && r.opaqueInitializedByte == 99);
  std::puts("borrowed constructor state retained");
}
int main(int argc, char **argv) {
  assert(argc >= 2);
  if (!std::strcmp(argv[1], "borrowed_ctor")) {
    borrowedConstructors();
    return 0;
  }
  construct(!std::strcmp(argv[1], "remote"),
            argc > 2 && std::atoi(argv[2]) == 2);
}
