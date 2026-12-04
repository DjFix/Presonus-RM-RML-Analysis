#ifdef NDEBUG
#error "storage7 replay requires assertions enabled"
#endif
#include "core/portable/corefile.h"
#include "core/portable/coreparams.h"
#include "core/portable/corepersistence.h"
#include "core/portable/coreworker.h"
#include "presonus/mixer/AVBCascadeManager.hpp"
#include "presonus/mixer/MixerComponent.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PresetNameCache.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include "presonus/uc/NetworkItem.hpp"
#include "presonus/uc/client_implementation.hpp"
#include "presonus/uc/client_typed_origins.hpp"
#include "presonus/uc/message_attributes.hpp"
#include "presonus/uc/mutable_message_event.hpp"
#include "presonus/uc/server_implementation.hpp"
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <memory>
#include <sstream>
#include <stdexcept>
#include <thread>
#include <vector>
using namespace Core;
using namespace Core::Portable;
using namespace Presonus::UC;
using namespace Presonus::Mixer;
static unsigned networkSends = 0, activity = 0;
static bool throwNetwork = false;
static int expectedUnregisters = 1;
static const Event *lastSentHeader = nullptr;
static BackgroundTask *queuedTask = nullptr;
static FileIOCompletionHandler *queuedHandler = nullptr;
static std::string queuedFilename;
static const IStorageFilter *selectedFilter = nullptr;
static Component *selectedTarget = nullptr;
static bool failQueue = false, throwSave = false;
// Borrowed observation of the actual production-created handler handed to
// the rejected queue call. The fixture never takes ownership or deletes it.
static FileIOCompletionHandler *rejectedHandler = nullptr;
static unsigned rejectedHandlerFrees = 0;
static void *watched = nullptr;
static unsigned frees = 0;
static bool recording = false;
static bool realQueue = false;
static unsigned selectedSelector = 0;
static void *realTask = nullptr, *realHandler = nullptr;
static std::atomic<unsigned> taskFrees{0}, handlerFrees{0};
static void marker() {}
static std::string q(const char *v) {
  std::ostringstream s;
  s << std::quoted(v ? v : "");
  return s.str();
}
static void emit(const std::string &v) {
  if (recording)
    std::cout << v << '\n';
}
void operator delete(void *p) noexcept {
  const bool rejected = p && p == rejectedHandler;
  if (p && p == realTask)
    ++taskFrees;
  if (p && p == realHandler)
    ++handlerFrees;
  if (p && p == watched)
    ++frees;
  std::free(p);
  // Count only after the actual deallocator returned, using pointer identity
  // captured from the real queue argument, without reading ended storage.
  if (rejected)
    ++rejectedHandlerFrees;
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct FixtureNetwork : Presonus::UC::NetworkManager {
  presonus::uc::ClientTypedOrigins &origins;
  presonus::uc::NetworkManagerState &configuration;
  FixtureNetwork(presonus::uc::NetworkManagerState &s,
                 presonus::uc::ClientTypedOrigins &o)
      : NetworkManager(s), origins(o), configuration(s) {}
  void onServerAdded(void *,
                     const Presonus::UC::DiscoveryDescriptor &) override {
    std::abort();
  }
  void onServerRemoved(void *) override { std::abort(); }
  void onConnectionError(Presonus::UC::Connection *, bool) override {
    std::abort();
  }
  int unregistered = 0;
  ~FixtureNetwork() {
    if (unregistered != expectedUnregisters)
      std::abort();
  }
  int sendEvent(const Presonus::UC::Event &e, int flags) override {
    if (flags)
      std::abort();
    lastSentHeader = &e;
    const auto *message = origins.get<Presonus::UC::MessageEvent>(&e);
    if (!message ||
        &configuration.messageView(configuration.context, e) != message)
      std::abort();
    MessageAttributes attributes(*message);
    ++networkSends;
    if (throwNetwork)
      throw std::runtime_error("offline network boundary");
    const int concreteManagerResult = NetworkManager::sendEvent(e, flags);
    if (concreteManagerResult != 101)
      std::abort();
    return concreteManagerResult;
  }
  int startup(unsigned char) override { std::abort(); }
  int shutdown() override { std::abort(); }
  int setPortNumber(unsigned short, unsigned short, int) override {
    std::abort();
  }
  int setLocalName(const char *) override { std::abort(); }
  int setNetworkPriority(int) override { std::abort(); }
  int registerListener(INetworkListener *) override { std::abort(); }
  int unregisterListener(INetworkListener *) override { std::abort(); }
  int registerServer(int &, IEventHandler *, const ServerInfo &, int) override {
    std::abort();
  }
  int unregisterServer(IEventHandler *) override { std::abort(); }
  int updateServer(IEventHandler *) override { std::abort(); }
  int addRemoteServer(int &, const char *, unsigned short, unsigned short, int,
                      const ServerInfo &) override {
    std::abort();
  }
  int removeRemoteServer(int) override { std::abort(); }
  int registerHandler(int &, IEventHandler *) override { std::abort(); }
  int unregisterHandler(IEventHandler *handler) override {
    if (!handler)
      std::abort();
    ++unregistered;
    return NetworkManager::unregisterHandler(handler);
  }
  int sendMulticastEvent(const Event &) override { std::abort(); }
  int setMulticastMapping(int, int, unsigned char, unsigned char) override {
    std::abort();
  }
  int processIdle() override { std::abort(); }
  int getServerContextInfo(ServerContextInfo &, int) override { std::abort(); }
  int addExternalConnection(IConnection *&, IDataChannel *, int, unsigned char,
                            IEventHandler *) override {
    std::abort();
  }
  int updateExternalConnection(IDataChannel *, int) override { std::abort(); }
  int removeExternalConnection(IDataChannel *) override { std::abort(); }
  int rescanAll(unsigned char) override { std::abort(); }
  int resetConnection() override { std::abort(); }
  int addErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int removeErrorReporter(INetworkErrorReporter *) override { std::abort(); }
  int simulateConnectionErrors() override { std::abort(); }
  int waitForOutgoingEvents(int) override { std::abort(); }
  int suspendNetworkAdapters(unsigned char) override { std::abort(); }
  int isSendingFromExternalConnection(int) override { std::abort(); }
  int handleEvent(void *, const Presonus::UC::Event &) override {
    std::abort();
  }
};
struct FixtureClient : Presonus::UC::ClientImplementation {
  FixtureClient(Presonus::UC::INetworkManager &m)
      : ClientImplementation(presonus::uc::ClientStatePortTag{}, m, 17, 23) {}
  std::uint64_t getSystemTime() const override { std::abort(); }
  void updateLevels(const Presonus::UC::MeterEvent &) override { std::abort(); }
  void receiveEvent(const Presonus::UC::TimeCodeEvent &) override {
    std::abort();
  }
  void receiveEvent(const Presonus::UC::ParamEvent &) override { std::abort(); }
  void receiveEvent(const Presonus::UC::MessageEvent &) override {
    std::abort();
  }
  void receiveEvent(const Presonus::UC::BinaryEvent &) override {
    std::abort();
  }
  void receiveEvent(const Presonus::UC::DebugEvent &) override { std::abort(); }
  void sendAllToServer() override { std::abort(); }
};
struct FixtureServer final : ServerImplementation {
  using ServerImplementation::ServerImplementation;
  int handleEvent(void *, const Event &) override { std::abort(); }
};
struct Boundary final : presonus::mixer::CascadeBoundary {
  void select(NetworkItem *, bool) override { std::abort(); }
  bool connectedClientPresent() override { std::abort(); }
  void connectionChanged(bool) override { std::abort(); }
  void updateChannelSelectionSync() override { std::abort(); }
};
struct Services final : presonus::mixer_component_port::MixerServices {
  void serverParamChanged(MixerComponent &, Parameter *, int) override {
    std::abort();
  }
  Component &parameterComponent(ChannelComponent &) const override {
    std::abort();
  }
  Presonus::LinkableComponent *linkIdentity(ChannelComponent *) const override {
    std::abort();
  }
  const IStorageFilter *storageFilter(int, bool) override { std::abort(); }
  void load(const InputStorage &) override { std::abort(); }
  void save(OutputStorage &) override { std::abort(); }
  bool muteExcluded(const ChannelComponent &) const override { std::abort(); }
  Parameter &muteSource(ChannelComponent &) override { std::abort(); }
  Parameter &muteDestination(ChannelComponent &) override { std::abort(); }
  Parameter &selection(ChannelComponent &) override { std::abort(); }
  const char *
  presetType(const Presonus::Panel::PresetComponent &) const override {
    std::abort();
  }
  void command(const char *, const char *, int) override { std::abort(); }
};
struct Parameters : Component {
  using Component::Component;
  mutable unsigned saves = 0;
  bool save(OutputStorage &storage) const override {
    ++saves;
    assert(storage.getFilter() == selectedFilter);
    if (this == selectedTarget ||
        (!selectedTarget && !std::strcmp(getName(), "parameters")))
      emit("[\"save\"]");
    if (throwSave)
      throw std::runtime_error("save boundary exception");
    return Component::save(storage);
  }
  void params() {
    const ParamInfo infos[] = {PARAM_FLOAT(20, "gain", 0, 10, 3, 1, nullptr,
                                           nullptr, 0, PARAM_STORABLE),
                               PARAM_FLOAT(21, "secret", 0, 10, 7, 1, nullptr,
                                           nullptr, 0, PARAM_STORABLE),
                               PARAM_FLOAT(22, "loaded_num", 0, 10, 5, 1,
                                           nullptr, nullptr, 0,
                                           PARAM_STORABLE)};
    addParameters(infos, 3, true);
  }
};
extern "C" IStorageFilter *real_filter(
    MixerComponent *, MixerComponentBase::Filter,
    Component *) asm("__real__ZN8Presonus5Mixer14MixerComponent9getFilterENS0_"
                     "18MixerComponentBase6FilterEPN4Core8Portable9ComponentE");
extern "C" IStorageFilter *wrap_filter(
    MixerComponent *, MixerComponentBase::Filter,
    Component *) asm("__wrap__ZN8Presonus5Mixer14MixerComponent9getFilterENS0_"
                     "18MixerComponentBase6FilterEPN4Core8Portable9ComponentE");
extern "C" IStorageFilter *
wrap_filter(MixerComponent *m, MixerComponentBase::Filter f, Component *t) {
  emit("[\"filter\"," + std::to_string(f.selector) + "," +
       std::to_string(t != nullptr) + "]");
  selectedSelector = f.selector;
  selectedTarget = t;
  selectedFilter = real_filter(m, f, t);
  return const_cast<IStorageFilter *>(selectedFilter);
}
extern "C" int real_send(ServerImplementation *, Event &, int) asm(
    "__real__ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_"
    "5EventEi");
extern "C" int wrap_send(ServerImplementation *, Event &, int) asm(
    "__wrap__ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_"
    "5EventEi");
static presonus::uc::ClientTypedOrigins *typed;
extern "C" int wrap_send(ServerImplementation *p, Event &e, int flags) {
  const auto *m = typed->get<MessageEvent>(&e);
  assert(m);
  MessageAttributes a(*m);
  emit("[\"notification\"," + q(a.getID()) + "," +
       q(a.getString("presetFile")) + "," + q(a.getString("presetName")) + "," +
       q(a.getString("presetType")) + "," + q(a.getURL()) + "," +
       std::to_string(e.type) + "," + std::to_string(flags) + "]");
  return real_send(p, e, flags);
}
extern "C" void real_cascade(AVBCascadeManager *, const char *, int) asm(
    "__real__ZN8Presonus5Mixer17AVBCascadeManager12presetStoredEPKci");
extern "C" void wrap_cascade(AVBCascadeManager *, const char *, int) asm(
    "__wrap__ZN8Presonus5Mixer17AVBCascadeManager12presetStoredEPKci");
extern "C" void wrap_cascade(AVBCascadeManager *p, const char *s, int slot) {
  emit("[\"cascade\"," + q(s) + "," + std::to_string(slot) + "]");
  real_cascade(p, s, slot);
}
extern "C" bool real_parse(
    Presonus::Panel::PresetNameCache *, const FileName &, CString64 &,
    CString32 &,
    int &) asm("__real__"
               "ZN8Presonus5Panel15PresetNameCache13parseFileNameERKN4Core8Port"
               "able8FileNameERNS2_13CStringBufferILi64EEERNS7_ILi32EEERi");
extern "C" bool wrap_parse(
    Presonus::Panel::PresetNameCache *, const FileName &, CString64 &,
    CString32 &,
    int &) asm("__wrap__"
               "ZN8Presonus5Panel15PresetNameCache13parseFileNameERKN4Core8Port"
               "able8FileNameERNS2_13CStringBufferILi64EEERNS7_ILi32EEERi");
extern "C" bool wrap_parse(Presonus::Panel::PresetNameCache *p,
                           const FileName &f, CString64 &name,
                           CString32 &category, int &slot) {
  bool ok = real_parse(p, f, name, category, slot);
  emit("[\"parse\"," + q(name.str()) + "," + q(category.str()) + "," +
       std::to_string(slot) + "," + std::to_string(ok) + "]");
  return ok;
}
extern "C" void real_cache(
    Presonus::Panel::PresetNameCache *, const char *, const char *,
    int) asm("__real__ZN8Presonus5Panel15PresetNameCache11cachePresetEPKcS3_i");
extern "C" void wrap_cache(
    Presonus::Panel::PresetNameCache *, const char *, const char *,
    int) asm("__wrap__ZN8Presonus5Panel15PresetNameCache11cachePresetEPKcS3_i");
extern "C" void wrap_cache(Presonus::Panel::PresetNameCache *p, const char *n,
                           const char *c, int slot) {
  emit("[\"cache\"," + q(n) + "," + q(c) + "," + std::to_string(slot) + "]");
  real_cache(p, n, c, slot);
}
extern "C" bool wrap_delete(const char *) asm(
    "__wrap__ZN4Core8Portable9FileUtils10deleteFileEPKc");
extern "C" bool wrap_delete(const char *p) {
  emit("[\"delete\"," + q(p) + "]");
  return false;
}
extern "C" FileIOTaskID
wrap_background(const char *, const Attributes &, FileIOCompletionHandler *,
                Archiver::Format, FileStorageContext::Mode,
                int) asm("__wrap__"
                         "ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcR"
                         "KNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_"
                         "8Archiver6FormatENS0_18FileStorageContext4ModeEi");
// Actual FileUtils and PosixFileSystem execute; only libc removal is captured.
extern "C" int __wrap_remove(const char *p) {
  emit("[\"delete\"," + q(p) + "]");
  return -1;
}
extern "C" FileIOTaskID
real_background(const char *, const Attributes &, FileIOCompletionHandler *,
                Archiver::Format, FileStorageContext::Mode,
                int) asm("__real__"
                         "ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcR"
                         "KNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_"
                         "8Archiver6FormatENS0_18FileStorageContext4ModeEi");
extern "C" FileIOTaskID real_external(
    FileIOManager *, BackgroundTask *, const char *, FileIOCompletionHandler *,
    bool) asm("__real__ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_"
              "14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb");
extern "C" bool real_file(
    const char *, const Attributes &, Archiver::Format, FileStorageContext *,
    int) asm("__real__ZN4Core8Portable12ArchiveUtils10saveToFileEPKcRKNS0_"
             "10AttributesENS0_8Archiver6FormatEPNS0_18FileStorageContextEi");
static void data(const Attributes &a) {
  assert(selectedFilter);
  if (selectedSelector == 4) {
    assert(!a.contains("gain") && !a.contains("secret"));
    auto *eq = a.getAttributes("eq");
    assert(eq && eq->contains("gain") && eq->contains("secret"));
  }
  if (selectedSelector == 5)
    assert(a.contains("gain") && !a.contains("secret") &&
           !a.contains("loaded_num"));
  if (selectedSelector == 6 || selectedSelector == 7)
    assert(a.contains("gain") && a.contains("secret") &&
           !a.contains("loaded_num"));
  if (selectedSelector == 0)
    assert(a.contains("gain") && a.contains("secret") &&
           a.contains("loaded_num") && !a.contains("mixscene"));
  std::cout << "DATA " << a.countAttributes() << ' ' << a.contains("gain")
            << ' ' << a.contains("secret") << ' ' << a.contains("mixscene")
            << '\n';
}
extern "C" FileIOTaskID wrap_background(const char *f, const Attributes &a,
                                        FileIOCompletionHandler *h,
                                        Archiver::Format format,
                                        FileStorageContext::Mode mode,
                                        int flags) {
  assert(format == Archiver::kJSON && mode == FileStorageContext::kCopy &&
         flags == 0);
  emit("[\"background\"," + q(f) + ",0,0,0]");
  // Inspect actual filtered attributes before the explicit offline queue
  // boundary.
  data(a);
  if (realQueue) {
    realHandler = h;
    return real_background(f, a, h, format, mode, flags);
  }
  if (failQueue) {
    assert(h && !rejectedHandler && rejectedHandlerFrees == 0);
    rejectedHandler = h;
    // Reject without adopting h. Production savePreset must keep its unique_ptr
    // ownership and perform the actual deletion when returning false.
    return nullptr;
  }
  queuedHandler = h;
  queuedFilename = f;
  return reinterpret_cast<void *>(1);
}
extern "C" FileIOTaskID wrap_external(
    FileIOManager *, BackgroundTask *, const char *, FileIOCompletionHandler *,
    bool) asm("__wrap__ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_"
              "14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb");
extern "C" FileIOTaskID wrap_external(FileIOManager *manager, BackgroundTask *t,
                                      const char *f, FileIOCompletionHandler *h,
                                      bool progress) {
  assert(progress);
  if (realQueue) {
    realTask = t;
    realHandler = h;
    return real_external(manager, t, f, h, progress);
  }
  queuedTask = t;
  queuedHandler = h;
  queuedFilename = f;
  emit("[\"external\"," + q(f) + "," + std::to_string(h != nullptr) + ",1]");
  return reinterpret_cast<void *>(1);
}
extern "C" bool wrap_file(
    const char *, const Attributes &, Archiver::Format, FileStorageContext *,
    int) asm("__wrap__ZN4Core8Portable12ArchiveUtils10saveToFileEPKcRKNS0_"
             "10AttributesENS0_8Archiver6FormatEPNS0_18FileStorageContextEi");
extern "C" bool wrap_file(const char *f, const Attributes &a,
                          Archiver::Format format, FileStorageContext *context,
                          int flags) {
  assert(format == Archiver::kJSON && !context && flags == 0);
  emit("[\"file\"," + q(f) + ",0,0,0]");
  data(a);
  if (realQueue)
    return real_file(f, a, format, context, flags);
  return false;
}
int main(int argc, char **argv) {
  assert(argc == 10);
  realQueue = std::getenv("STORAGE_REPLAY_REAL") != nullptr;
  throwSave = std::getenv("STORAGE_REPLAY_THROW_SAVE") != nullptr;
  int method = std::atoi(argv[1]), slot = std::atoi(argv[2]),
      notify = std::atoi(argv[4]), roster = std::atoi(argv[6]);
  std::string extension = argv[3];
  bool child = std::atoi(argv[5]);
  throwNetwork = std::atoi(argv[7]) != 0;
  failQueue = std::atoi(argv[8]) != 0;
  const char *display = std::getenv("STORAGE_REPLAY_NAME");
  if (!display)
    display = "Display";
  const auto directOffset = std::strtoull(argv[9], nullptr, 16);
  presonus::uc::ClientTypedOrigins origins;
  typed = &origins;
  presonus::uc::EventDispatcherState dispatchState;
  EventDispatcher dispatcher(dispatchState);
  presonus::uc::FactoryRegistry registry;
  EventFactory factory(registry);
  presonus::uc::NetworkManagerState networkState{dispatcher, factory};
  networkState.context = &origins;
  networkState.messageView = [](void *p,
                                const Event &e) -> const MessageEvent & {
    auto *v =
        static_cast<presonus::uc::ClientTypedOrigins *>(p)->get<MessageEvent>(
            &e);
    assert(v);
    return *v;
  };
  FixtureNetwork network(networkState, origins);
  FixtureClient client(network);
  std::vector<std::unique_ptr<ClientSubscription>> clients;
  for (int i = 0; i < roster; ++i)
    clients.push_back(std::make_unique<ClientSubscription>(100 + i));
  FixtureServer server(std::move(clients));
  server.bindSourcePortSender(network, 77, &activity,
                              [](void *p) { ++*static_cast<unsigned *>(p); });
  Boundary boundary;
  Component peer("peer");
  NetworkItem item(&peer);
  AVBCascadeManager cascade(boundary, notify == 2 ? &item : nullptr);
  cascade.sourcePortBindClients({{&peer, &peer, &client}});
  cascade.sourcePortBindMessageOrigins(origins);
  Parameters parameters("parameters");
  parameters.params();
  auto *target = new Parameters("target");
  target->params();
  auto *eq = new Component("eq");
  const ParamInfo eqInfos[] = {
      PARAM_FLOAT(20, "gain", 0, 10, 3, 1, nullptr, nullptr, 0, PARAM_STORABLE),
      PARAM_FLOAT(21, "secret", 0, 10, 7, 1, nullptr, nullptr, 0,
                  PARAM_STORABLE)};
  eq->addParameters(eqInfos, 2, true);
  target->addChild(eq);
  if (child)
    parameters.addChild(target);
  auto *skip = new Parameters("mixscene");
  skip->params();
  parameters.addChild(skip);
  Component notification("notification");
  Component settings("settings");
  for (int t = 7; t <= 48; ++t) {
    ParamInfo info = PARAM_FLOAT(t, "setting", 0, 1, 1, 1, nullptr, nullptr, 0,
                                 PARAM_STORABLE);
    settings.addParameters(&info, 1, true);
  }
  MixerComponentBase mixer;
  mixer.sceneSettings = &settings;
  presonus::mixer_component_port::MixerState mixerState;
  Services services;
  MixerComponent filters(mixerState, services);
  filters.bindFilterState(mixer);
  mixer.presetProviders = {&parameters, &notification, &filters,
                           &server,     &origins,      &cascade};
  auto &manager = Presonus::Panel::PresetNameManager::instance();
  const std::string type = extension == "scene"    ? "scene"
                           : extension == "geq"    ? "geq"
                           : extension == "reverb" ? "reverb"
                           : extension == "delay"  ? "delay"
                                                   : "channel";
  const char *folder =
      realQueue ? std::getenv("STORAGE_REPLAY_FOLDER") : "/local/presets";
  manager.registerPresetType(type.c_str(), 'x', folder, 5, 0, nullptr, 0);
  auto *cache = manager.lookupCache(type.c_str());
  cache->cachePreset("Old", "", slot);

  std::string filename = "presets/" + type + "/" + std::to_string(slot + 1) +
                         ".  New  ." + extension;
  bool result = false, exception = false;
  recording = true;
  try {
    if (method == 0) {
      mixer.presetProviders = {};
      mixer.saveServices.completed = [](FileName, const char *, const char *,
                                        int) { std::abort(); };
      mixer.presetSaved(FileName("callback.channel"), display, "channel", slot);
    } else if (method == 1)
      mixer.presetSaved(FileName("callback.channel"), display, "channel", slot);
    else if (method == 2 || method == 3)
      result = mixer.savePreset(FileName(filename.c_str()), display,
                                ConstString(child ? "target" : "absent"));
    else
      result =
          mixer.saveScene(FileName(filename.c_str()), "unused", notify != 0);
    if (!realQueue && (method == 3 || method == 5)) {
      assert(queuedHandler);
      Dl_info di{};
      assert(dladdr(reinterpret_cast<void *>(&marker), &di));
      auto exact =
          reinterpret_cast<void (*)(FileIOCompletionHandler *, const char *)>(
              reinterpret_cast<std::uintptr_t>(di.dli_fbase) + directOffset);
      assert((*reinterpret_cast<void ***>(queuedHandler))[2] ==
             reinterpret_cast<void *>(exact));
      exact(queuedHandler, "changed.callback");
    }
    if (!realQueue && method == 6) {
      assert(queuedTask);
      Dl_info di{};
      assert(dladdr(reinterpret_cast<void *>(&marker), &di));
      auto exact = reinterpret_cast<void (*)(BackgroundTask *)>(
          reinterpret_cast<std::uintptr_t>(di.dli_fbase) + directOffset);
      assert((*reinterpret_cast<void ***>(queuedTask))[3] ==
             reinterpret_cast<void *>(exact));
      exact(queuedTask);
    }
  } catch (const std::exception &) {
    exception = true;
  }
  if (failQueue) {
    assert(!realQueue && method == 2 && !result && !exception);
    assert(rejectedHandler && rejectedHandlerFrees == 1);
    assert(!queuedHandler && !queuedTask && !realHandler && !realTask);
    std::cout << "OWNERSHIP " << static_cast<const void *>(rejectedHandler)
              << ' ' << rejectedHandlerFrees << " 0\n";
    // Stop watching the freed address before unrelated later allocations could
    // reuse it. This clears observation state, never deletes the handler.
    rejectedHandler = nullptr;
  }
  if (realQueue) {
    const auto deadline =
        std::chrono::steady_clock::now() + std::chrono::seconds(10);
    while (FileIOManager::instance().hasTasks() ||
           (method >= 4 && taskFrees == 0)) {
      FileIOManager::instance().idle();
      assert(std::chrono::steady_clock::now() < deadline);
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    FileIOManager::instance().idle();
    FileIOManager::instance().terminate();
    assert(handlerFrees == (method >= 4 && notify == 0 ? 0 : 1));
    assert(taskFrees == (method >= 4 ? 1 : 0));
    realTask = nullptr;
    realHandler = nullptr;
    const std::string output = std::string(folder) + "/" +
                               filename.substr(filename.find_last_of('/') + 1);
    Attributes saved(AttributeAllocator::getDefault());
    assert(ArchiveUtils::loadFromFile(saved, output.c_str()));
    if (method >= 4)
      assert(!saved.contains("mixscene") && saved.contains("gain") &&
             saved.contains("secret"));
    std::cout << "QUEUE " << taskFrees << ' ' << handlerFrees << ' ' << output
              << '\n';
  }
  recording = false;
  if (lastSentHeader)
    assert(!origins.get<MessageEvent>(lastSentHeader));
  if (queuedTask) {
    watched = queuedTask;
    delete queuedTask;
    assert(frees == 1);
    watched = nullptr;
  }
  if (queuedHandler) {
    watched = queuedHandler;
    frees = 0;
    delete queuedHandler;
    assert(frees == 1);
    watched = nullptr;
  }
  if (!child)
    delete target;
  std::cout << "RESULT " << result << ' ' << exception << ' ' << networkSends
            << ' ' << activity << '\n';
}
