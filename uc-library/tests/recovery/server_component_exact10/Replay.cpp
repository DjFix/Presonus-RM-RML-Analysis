#include "presonus/uc/ServerComponent.hpp"
#include "presonus/uc/ServerRootComponent.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
using namespace Presonus::UC;
struct Probe : ServerComponent {
  using ServerComponent::ServerComponent;
  bool feedback() const { return paramList.isFeedbackNeeded(); }
  bool suppressed() const { return serverDataSuppressed_; }
  bool publicParams() const { return paramList.hasPublicParams(); }
};
int main(int argc, char **argv) {
  assert(argc == 2);
  const std::string mode = argv[1];
  if (mode == "constructor") {
    for (const char *name :
         {"", "alpha", "server node", "0123456789012345678901234567890"}) {
      Probe p(name);
      assert(std::strcmp(p.getName(), name) == 0);
      assert(p.feedback() && !p.suppressed());
      assert(!p.needsSave() && p.getStorageTag() == 0);
      assert(!p.getParent() && !p.countChildren() && !p.countParameters());
      std::cout << p.feedback() << ' ' << p.suppressed() << '\n';
    }
  } else if (mode == "cast") {
    Probe p;
    for (int id : {0x5376436f, 0x436f6d70, 0x53765274, 0, -1, 1, 0x5376436e,
                   0x53764370, 0x436f6d6f, 0x436f6d71})
      std::cout << (p.castTo(id) == &p) << '\n';
    Core::Portable::Component *base = &p;
    assert(base->castTo(ServerComponent::kTypeID) == &p);
    assert(p.castTo(Core::Portable::IParamObserver::kTypeID) == nullptr);
    ServerRootComponent root;
    assert(root.castTo(ServerComponent::kTypeID) == &root);
    assert(root.castTo(ServerRootComponent::kTypeID) == &root);
  } else if (mode == "root") {
    // Every parent owns its children through the actual provider destructor.
    for (int scenario = 0; scenario < 7; ++scenario) {
      auto *leaf = new Probe;
      auto *top = static_cast<Core::Portable::Component *>(leaf);
      ServerRootComponent *nearest = nullptr;
      const int depth[] = {0, 1, 1, 2, 3, 3, 5};
      for (int i = 0; i < depth[scenario]; ++i) {
        const bool isRoot = (scenario >= 2 && i == depth[scenario] - 1) ||
                            (scenario == 5 && i == 0);
        Core::Portable::Component *parent;
        if (isRoot) {
          auto *root = new ServerRootComponent("root");
          if (!nearest)
            nearest = root;
          parent = root;
          assert(root->getRoot() == root);
        } else if (i % 2)
          parent = new Probe("middle");
        else
          parent = new Core::Portable::Component("plain");
        parent->addChild(top);
        top = parent;
      }
      assert(leaf->getRoot() == nearest);
      std::cout << (leaf->getRoot() != nullptr) << ' '
                << (nearest ? (scenario == 5 ? 0 : depth[scenario] - 1) : -1)
                << '\n';
      delete top;
    }
  } else if (mode == "data") {
    for (int priv = 0; priv < 2; ++priv)
      for (int storable = 0; storable < 2; ++storable)
        for (int count = 0; count < 3; ++count)
          for (int children = 0; children < 3; ++children) {
            Probe p;
            Core::Portable::ParamInfo infos[2] = {};
            for (int i = 0; i < count; ++i) {
              infos[i].type = Core::Portable::ParamInfo::kInt;
              infos[i].tag = i;
              std::strcpy(infos[i].name, i ? "second" : "first");
              infos[i].maxValue = 10;
              infos[i].flags =
                  (priv ? Core::Portable::ParamInfo::kPrivate : 0) |
                  (storable ? Core::Portable::ParamInfo::kStorable : 0);
            }
            p.addParameters(infos, count);
            for (int i = 0; i < children; ++i)
              p.addChild(new Core::Portable::Component("child"));
            assert(p.countParameters() == count &&
                   p.countChildren() == children);
            assert(p.publicParams() == (count && !priv));
            std::cout << p.hasServerData() << '\n';
          }
  } else
    return 2;
}
