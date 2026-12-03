#include "presonus/mixer/setup_property_applications.hpp"
#include "presonus/uc/ClientRootComponent.hpp"

#include <cassert>
#include <cstdlib>
#include <cstring>
#include <iostream>

namespace {
using Presonus::Mixer::MixerApplication;
using namespace Presonus::UC;

class App final : public MixerApplication {
public:
  App() = default;
  using MixerApplication::portableCurrentApplication;

  void onProgress(const char *, float) override { std::abort(); }
  ClientRootComponent *createClientComponent(const NetworkItem &) override {
    std::abort();
  }
  Presonus::NOAA::NOAASetupProperty getNOAASetupProperty() const override {
    std::abort();
  }
};

void *expectedClient;
void *expectedChild;
enum class Stage {
  Idle,
  Live,
  Derived,
  ChildDestroyed,
  ChildFreed,
  ClientFreed
};
Stage stage;
bool expectDerived;

class ObserverChild final : public Core::Portable::Component {
public:
  ObserverChild() : Component("owned child") {}
  ~ObserverChild() override {
    assert(this == expectedChild);
    assert(stage == (expectDerived ? Stage::Derived : Stage::Live));
    stage = Stage::ChildDestroyed;
  }
};

class DerivedClient final : public ClientRootComponent {
public:
  DerivedClient() : ClientRootComponent("derived") {}
  ~DerivedClient() override {
    assert(this == expectedClient && stage == Stage::Live);
    stage = Stage::Derived;
  }
};

void observeDelete(void *p) {
  if (p == expectedChild && p) {
    assert(stage == Stage::ChildDestroyed);
    expectedChild = nullptr;
    stage = Stage::ChildFreed;
  }
  if (p == expectedClient && p) {
    assert(stage == Stage::ChildFreed);
    expectedClient = nullptr;
    stage = Stage::ClientFreed;
  }
}

[[gnu::noinline]] void direct(MixerApplication &app, ClientRootComponent *p) {
  app.MixerApplication::releaseClientComponent(p);
}
[[gnu::noinline]] void secondary(INetworkClientFactory &factory,
                                 ClientRootComponent *p) {
  factory.releaseClientComponent(p);
}
} // namespace

extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __wrap__ZdlPv(void *p) {
  observeDelete(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t size) {
  observeDelete(p);
  __real__ZdlPvm(p, size);
}

int main(int argc, char **argv) {
  assert(argc == 3);
  App app;
  MixerApplication &primary = app;
  INetworkClientFactory &factory = app;
  assert(static_cast<void *>(&factory) != static_cast<void *>(&primary));
  assert(App::portableCurrentApplication() == &app);
  const bool viaInterface = std::strcmp(argv[1], "secondary") == 0;
  assert(viaInterface || std::strcmp(argv[1], "direct") == 0);
  const bool concrete = std::strcmp(argv[2], "concrete") == 0;
  const bool derived = std::strcmp(argv[2], "derived") == 0;
  assert(concrete || derived || std::strcmp(argv[2], "null") == 0);

  ClientRootComponent *client = nullptr;
  if (concrete || derived) {
    client = derived ? new DerivedClient : new ClientRootComponent("concrete");
    auto *child = new ObserverChild;
    client->addChild(child);
    expectedChild = child;
    expectedClient = client;
    expectDerived = derived;
    stage = Stage::Live;
  }
  if (viaInterface)
    secondary(factory, client);
  else
    direct(primary, client);
  assert(App::portableCurrentApplication() == &app);
  assert(stage == ((concrete || derived) ? Stage::ClientFreed : Stage::Idle));
  assert(!expectedChild && !expectedClient);
  std::cout << argv[1] << ' ' << argv[2] << ' ' << (stage == Stage::ClientFreed)
            << '\n';
}
