#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "FixtureSupport.hpp"
#include "FxDspSourceAdapter.hpp"
#include "core/portable/corepersistence.h"
#include "core/portable/coreworker.h"
#include "core/system/corethread.h"
#include "presonus/dsp/ControllerInfo.hpp"
#include "presonus/mixer/FXComponent.hpp"
#include "presonus/panel/FxPresetComponent.hpp"
#include "presonus/panel/PresetNameCache.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include <cassert>
#include <condition_variable>
#include <cstdlib>
#include <fcntl.h>
#include <filesystem>
#include <fstream>
#include <linux/landlock.h>
#include <mutex>
#include <sys/prctl.h>
#include <sys/syscall.h>
#include <unistd.h>
struct FenceState {
  std::mutex mutex;
  std::condition_variable changed;
  bool done = false;
};
struct Fence : BackgroundTask {
  FenceState &state;
  explicit Fence(FenceState &s) : state(s) {}
  void work() override {}
  ~Fence() {
    std::lock_guard<std::mutex> lock(state.mutex);
    state.done = true;
    state.changed.notify_one();
  }
};
void finish() {
  auto &io = FileIOManager::instance();
  do {
    FenceState state;
    io.addExternalTask(new Fence(state));
    {
      std::unique_lock<std::mutex> lock(state.mutex);
      state.changed.wait(lock, [&] { return state.done; });
    }
    io.idle();
  } while (io.hasTasks());
  io.terminate();
  io.idle();
}
void confine() {
  const char *folder = std::getenv("PRESONUS_TEST_WORK");
  assert(folder);
  std::filesystem::create_directories(folder);
  const auto rights =
      LANDLOCK_ACCESS_FS_WRITE_FILE | LANDLOCK_ACCESS_FS_REMOVE_DIR |
      LANDLOCK_ACCESS_FS_REMOVE_FILE | LANDLOCK_ACCESS_FS_MAKE_CHAR |
      LANDLOCK_ACCESS_FS_MAKE_DIR | LANDLOCK_ACCESS_FS_MAKE_REG |
      LANDLOCK_ACCESS_FS_MAKE_SOCK | LANDLOCK_ACCESS_FS_MAKE_FIFO |
      LANDLOCK_ACCESS_FS_MAKE_BLOCK | LANDLOCK_ACCESS_FS_MAKE_SYM;
  landlock_ruleset_attr rules{};
  rules.handled_access_fs = rights;
  int fd = syscall(SYS_landlock_create_ruleset, &rules, sizeof(rules), 0);
  assert(fd >= 0);
  int parent = open(folder, O_PATH | O_CLOEXEC);
  assert(parent >= 0);
  landlock_path_beneath_attr path{};
  path.allowed_access = rights;
  path.parent_fd = parent;
  assert(syscall(SYS_landlock_add_rule, fd, LANDLOCK_RULE_PATH_BENEATH, &path,
                 0) == 0);
  assert(prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) == 0);
  assert(syscall(SYS_landlock_restrict_self, fd, 0) == 0);
  close(parent);
  close(fd);
}

struct CacheSink : Presonus::Panel::PresetNameCache::ObserverSink {
  void changed(Presonus::Panel::PresetNameCache::Delegate *,
               Presonus::Panel::PresetNameCache &, int, const char *,
               const char *) override {}
  void rebuilt(Presonus::Panel::PresetNameCache::Delegate *,
               Presonus::Panel::PresetNameCache &) override {}
};
struct PresetBindings : PresetServices {
  int selectedSlot(const Presonus::Panel::PresetComponent &p) const override {
    return int(p.getParameterByTag(0)->getValue());
  }
  const char *
  presetFolder(const Presonus::Panel::PresetComponent &) const override {
    return "reverb";
  }
  bool hasSelectedSlotParameter(
      const Presonus::Panel::PresetComponent &) const override {
    return true;
  }
};
struct FXApp : presonus::mixer_fx::AppBoundary {
  int updates = 0;
  void setControllerDirty() override {}
  unsigned getTypeNumber() override { return 0; }
  void updateTypeName() override { ++updates; }
  void handleTypeChange(bool edit) override { assert(!edit); }
};
struct RealController : Presonus::Dsp::Controller {
  std::array<float, 4> values{};
  RealController() : Controller(presonus::dsp::ControllerSourceTag{}) {}
  float getValue(int i) const override { return values.at(i); }
  float setValue(int i, float v) override {
    values.at(i) = v;
    return v;
  }
  void doUpdates() override {}
};
static void *watchedChildren[16]{};
static int watchedCount = 0, childFrees = 0;
static void (*childFreeCheck)(int) = nullptr;
void operator delete(void *p) noexcept {
  for (int i = 0; i < watchedCount; ++i)
    if (p == watchedChildren[i]) {
      ++childFrees;
      if (childFreeCheck)
        childFreeCheck(i);
    }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
namespace presonus::panel {
struct PresetCacheAccess {
  static int observers(Presonus::Panel::PresetNameCache &c) {
    return c.observers.count();
  }
};
struct FxPresetTestAccess {
  static int count(Presonus::Panel::FxPresetComponent &p) {
    return p.recalls.count();
  }
  static auto child(Presonus::Panel::FxPresetComponent &p, int i) {
    return p.recalls.at(i);
  }
  static void nullChild(Presonus::Panel::FxPresetComponent &p, int i) {
    p.ownedRecalls->getItems()[i] = nullptr;
  }
  static int selected(Presonus::Panel::FxPresetComponent &p) {
    for (int i = 0; i < p.recalls.count(); ++i)
      if (p.recalls.at(i) == p.currentChild)
        return i;
    return -1;
  }
};
} // namespace presonus::panel
static Presonus::Panel::PresetNameCache *liveCaches[16]{};
static int remainingObservers[16]{};
static void checkChildFree(int index) {
  auto *cache = liveCaches[index];
  int expected = 0;
  for (int j = 0; j < watchedCount; ++j)
    if (liveCaches[j] == cache)
      expected += remainingObservers[j];
  assert(presonus::panel::PresetCacheAccess::observers(*cache) == expected - 1);
  remainingObservers[index] = 0;
}
struct StorageTree : Component {
  bool failLoad = false, failSave = false, throwLoad = false;
  Presonus::Mixer::FXComponent *effect = nullptr;
  mutable const IStorageFilter *saveFilter = nullptr;
  const IStorageFilter *loadFilter = nullptr;
  bool sawLoading = false, resetCancel = false, resetLock = false;
  const Attributes *loadedAttributes = nullptr;
  std::string loadedMode;
  void detach(Parameter *p) { paramList.remove(p); }
  bool save(OutputStorage &storage) const override {
    saveFilter = storage.getFilter();
    return failSave ? false : Component::save(storage);
  }
  bool load(const InputStorage &storage) override {
    sawLoading = effect->sourcePortState().load->loading;
    resetCancel = storage.getCancelHook() == nullptr;
    resetLock = storage.getLock() == nullptr;
    loadedAttributes = &storage.getAttributes();
    loadedMode = storage.getMode();
    loadFilter = storage.getFilter();
    if (throwLoad)
      throw std::runtime_error("fixture tree load throws");
    return failLoad ? false : Component::load(storage);
  }
};
struct AlwaysCancel : IStorageCancelHook {
  bool shouldCancelStorage() const override { return true; }
};
extern "C" void
recallD1(void *) asm("_ZN8Presonus5Panel23FXPresetRecallComponentD1Ev");
extern "C" void
recallD2(void *) asm("_ZN8Presonus5Panel23FXPresetRecallComponentD2Ev");
struct StandaloneServices : presonus::fx_preset_recall_port::FxRecallServices {
  presonus::fx_preset_recall_port::FxRecallCache cache;
  FileName presetPath(unsigned, const char *) override { return FileName(""); }
  void presetInfo(char *p, int n, unsigned, const char *) override {
    if (n)
      p[0] = 0;
  }
  presonus::fx_preset_recall_port::FxRecallCache *
  lookupCache(const char *) override {
    return &cache;
  }
};
void standaloneVariants() {
  for (int variant = 0; variant < 3; ++variant)
    for (int duplicate = 0; duplicate < 2; ++duplicate) {
      StandaloneServices services;
      ParamInfo info{};
      info.type = ParamInfo::kFloat;
      info.minValue = 0;
      info.maxValue = 98;
      NumericParam slot(info), loaded(info), typenameParam(info),
          presetName(info), type(info);
      void *memory =
          ::operator new(sizeof(Presonus::Panel::FXPresetRecallComponent));
      auto *child = new (memory) Presonus::Panel::FXPresetRecallComponent(
          services, slot, loaded, typenameParam, presetName, type, "reverb", 0);
      child->init();
      assert(services.cache.delegates.count() == 1);
      if (duplicate)
        services.cache.delegates.add(child);
      if (variant == 0)
        delete child;
      else {
        if (variant == 1)
          recallD1(child);
        else
          recallD2(child);
        ::operator delete(memory);
      }
      assert(services.cache.delegates.count() == duplicate);
    }
  std::cout
      << "six explicit standalone D0/D1/D2 initialized cleanup cases passed\n";
}
int main(int argc, char **argv) {
  if (argc > 1 && std::string(argv[1]) == "variants") {
    standaloneVariants();
    return 0;
  }
  confine();
  const std::string mode = argc > 1 ? argv[1] : "smoke";
  const int count = argc > 2 ? std::stoi(argv[2]) : 1;
  Services mixServices;
  presonus::mixer_component_port::MixerState mixState;
  MixerComponent mixer(mixState, mixServices);
  MixerComponentBase base;
  PresetBindings bindings;
  auto panel = std::make_unique<Presonus::Panel::FxPresetComponent>(
      bindings, nullptr, nullptr, 0);
  auto *preset = panel->sourcePortPreset();
  std::array<ParamInfo, 3> baseInfo{};
  for (int i = 0; i < 3; ++i) {
    auto &p = baseInfo[i];
    p.tag = i;
    p.type = i ? ParamInfo::kString : ParamInfo::kFloat;
    p.minValue = 0;
    p.maxValue = 98;
    preset->addParameters(&p, 1);
  }
  Component selection;
  ParamInfo selectionInfo{};
  selectionInfo.tag = 13;
  selectionInfo.type = ParamInfo::kFloat;
  selectionInfo.minValue = 0;
  selectionInfo.maxValue = 100;
  selection.addParameters(&selectionInfo, 1);
  panel->fxParameters = &selection;
  CacheSink sink;
  const auto folder =
      std::filesystem::absolute(std::getenv("PRESONUS_TEST_WORK")) /
      std::to_string(getpid());
  std::filesystem::create_directories(folder);
  Presonus::Panel::PresetNameCache reverb("reverb", FileName(folder.c_str()),
                                          99, 0, sink),
      delay("delay", FileName(folder.c_str()), 99, 0, sink);
  Presonus::Panel::PresetNameManager manager;
  assert(manager.sourcePortAddCache(&reverb));
  assert(manager.sourcePortAddCache(&delay));
  std::array<ParamInfo, 5> effectInfo{};
  StorageTree parameters;
  const char *names[] = {"type", "value", "other", "loaded_type", "loaded_num"};
  for (int i = 0; i < 5; ++i) {
    auto &p = effectInfo[i];
    p.tag = i;
    p.type = ParamInfo::kFloat;
    p.minValue = 0;
    p.maxValue = 100;
    p.flags = ParamInfo::kStorable;
    std::strcpy(p.name, names[i]);
    parameters.addParameters(&p, 1);
  }
  FXApp app;
  presonus::mixer_fx::State state{parameters, *parameters.getParameterByTag(0),
                                  *parameters.getParameterByTag(3), app};
  RealController controller;
  Presonus::Dsp::ParamDescriptorList descriptorList(
      presonus::dsp::DescriptorSourceTag{});
  for (int i = 0; i < 4; ++i)
    descriptorList.addFloat(i, names[i], "", "", 0, 100, 0, "", "", 0, 1);
  controller.sourceState().descriptorList = &descriptorList;
  controller.sourceState().descriptors = &descriptorList.sourceDescriptors();
  Presonus::Mixer::FXComponent effect(state);
  parameters.effect = &effect;
  FxDspSourceAdapter adapter(parameters, controller);
  Presonus::DspComponent dsp("fx", &controller);
  dsp.bind(adapter);
  presonus::mixer_fx::LoadState loadState{dsp, *parameters.getParameterByTag(0),
                                          *parameters.getParameterByTag(1),
                                          *parameters.getParameterByTag(2)};
  state.load = &loadState;
  Core::Vector<Presonus::Mixer::FXComponent *> effects;
  for (int i = 0; i < count; ++i)
    effects.add(&effect);
  // A partial Scene settings provider must not be queried/reset by FX binding.
  base.sceneSettings = &parameters;
  panel->bindPersistence(mixer, base, effects, manager);
  if (mode == "initThrow") {
    std::unique_ptr<Parameter> detached(parameters.getParameterByTag(4));
    parameters.detach(detached.get());
    bool caught = false;
    try {
      panel->init();
    } catch (const std::logic_error &) {
      caught = true;
    }
    assert(caught && preset->countChildren() == 0);
    panel.reset();
    std::cout << "constructor failure leaves no child ownership or observer "
                 "registration\n";
    return 0;
  }
  panel->init();
  using Access = presonus::panel::FxPresetTestAccess;
  if (mode == "init") {
    std::cout << "{\"count\":" << Access::count(*panel)
              << ",\"selected\":" << Access::selected(*panel)
              << ",\"labels\":[";
    for (int i = 0; i < Access::count(*panel); ++i)
      std::cout << (i ? "," : "") << "\"" << Access::child(*panel, i)->getName()
                << "\"";
    std::cout << "],\"params\":[";
    if (count)
      for (int tag = 100; tag <= 102; ++tag) {
        auto *p = panel->getRecallParameter(0, tag);
        std::cout << (tag == 100 ? "" : ",") << "{\"type\":" << p->getType()
                  << ",\"tag\":" << p->getTag() << ",\"name\":\""
                  << p->getName() << "\",\"minimum\":" << p->getMin()
                  << ",\"maximum\":" << p->getMax()
                  << ",\"default\":" << p->getDefault()
                  << ",\"storable\":" << int(p->isStorable()) << "}";
      }
    std::cout << "]}\n";
    watchedCount = Access::count(*panel);
    childFrees = 0;
    for (int i = 0; i < watchedCount; ++i) {
      watchedChildren[i] = Access::child(*panel, i);
      liveCaches[i] = i <= 1 ? &reverb : &delay;
      remainingObservers[i] = 1;
    }
    childFreeCheck = checkChildFree;
    panel.reset();
    assert(childFrees == watchedCount);
    assert(presonus::panel::PresetCacheAccess::observers(reverb) == 0);
    assert(presonus::panel::PresetCacheAccess::observers(delay) == 0);
    watchedCount = 0;
    return 0;
  }
  if (mode == "outer") {
    int match = std::stoi(argv[3]), nullSource = std::stoi(argv[4]),
        missingFront = std::stoi(argv[5]), missingBase = std::stoi(argv[6]);
    if (argc > 7 && std::stoi(argv[7]) >= 0)
      Access::nullChild(*panel, std::stoi(argv[7]));
    auto *source = match >= 0 && match < count
                       ? panel->getRecallParameter(match, 100)
                       : parameters.getParameterByTag(1);
    if (!source)
      source = parameters.getParameterByTag(1);
    source->setValue(7.f, false);
    if (missingFront)
      selectionInfo.tag = 99;
    if (missingBase)
      baseInfo[0].tag = 99;
    panel->recallFxPreset(nullSource ? nullptr : source);
    std::cout << "{\"front\":" << selection.getParameterAt(0)->getValue()
              << ",\"base\":" << preset->getParameterAt(0)->getValue() << "}\n";
    panel.reset();
    return 0;
  }
  if (mode == "load") {
    const int result = std::stoi(argv[3]);
    parameters.failLoad = result == 0;
    parameters.throwLoad = result < 0;
    Attributes attributes(AttributeAllocator::getDefault());
    auto *filter = mixer.getFilter({6}, nullptr);
    InputStorage storage(attributes, filter);
    Core::Threads::Lock lock;
    storage.setLock(&lock);
    AlwaysCancel cancel;
    storage.setCancelHook(&cancel);
    storage.setMode("caller");
    bool value = false, caught = false;
    try {
      value = effect.load(storage);
    } catch (const std::runtime_error &) {
      caught = true;
    }
    std::cout << "{\"result\":" << int(value)
              << ",\"loading\":" << int(state.load->loading)
              << ",\"during\":" << int(parameters.sawLoading)
              << ",\"filter\":" << int(parameters.loadFilter == filter)
              << ",\"cancel\":" << int(parameters.resetCancel)
              << ",\"lock\":" << int(parameters.resetLock) << ",\"attributes\":"
              << int(parameters.loadedAttributes == &attributes)
              << ",\"mode\":\"" << parameters.loadedMode
              << "\",\"thrown\":" << int(caught) << "}\n";
    panel.reset();
    return 0;
  }
  if (mode == "inner") {
    int empty = std::stoi(argv[3]), fileload = std::stoi(argv[4]),
        fxload = std::stoi(argv[5]);
    reverb.cachePreset("FixtureName", "", 0);
    auto filename = reverb.getFileNameForSlot(0, true);
    if (!empty) {
      if (fileload) {
        Attributes attributes(AttributeAllocator::getDefault());
        attributes.set("value", double(.5));
        attributes.set("loaded_num", double(7));
        assert(ArchiveUtils::saveToFile(filename.str(), attributes));
      } else {
        std::ofstream file(filename.str());
        file << "invalid fixture";
      }
    }
    parameters.failLoad = !fxload;
    parameters.getParameterByTag(4)->setValue(99, false);
    panel->getRecallParameter(0, 100)->setValue(0, false);
    const bool value = Access::child(*panel, 0)->recallFxPreset();
    std::cout << "{\"result\":" << int(value)
              << ",\"loaded\":" << parameters.getParameterByTag(4)->getValue()
              << ",\"loading\":" << int(state.load->loading) << "}\n";
    panel.reset();
    return 0;
  }
  if (mode == "store") {
    parameters.failSave = std::stoi(argv[3]) == 0;
    parameters.getParameterByTag(4)->setValue(99, false);
    preset->getParameterByTag(2)->fromString("FixtureName", false);
    bool result = panel->store();
    finish();
    std::cout << "{\"result\":" << int(result)
              << ",\"loaded\":" << parameters.getParameterByTag(4)->getValue()
              << ",\"filter\":"
              << int(parameters.saveFilter == mixer.getFilter({6}, nullptr))
              << ",\"refresh\":" << app.updates << "}\n";
    panel.reset();
    return 0;
  }
  auto *slot = panel->getRecallParameter(0, 100);
  assert(slot);
  preset->getParameterByTag(2)->fromString("Saved Fx", false);
  parameters.getParameterByTag(1)->setValue(0.75, false);
  assert(panel->store());
  finish();
  assert(app.updates == 1);
  parameters.getParameterByTag(1)->setValue(0.1, false);
  panel->recallFxPreset(slot);
  assert(parameters.getParameterByTag(1)->getValue() == 0.75f);
  assert(selection.getParameterByTag(13)->getValue() == 0);
  assert(!state.load->loading);
  Core::Portable::Attributes attrs(
      Core::Portable::AttributeAllocator::getDefault());
  Core::Portable::InputStorage storage(attrs);
  for (unsigned flags : {0u, 1u, 2u, 3u}) {
    controller.sourceState().word20 = flags;
    assert(effect.load(storage));
    assert(controller.sourceState().word20 == 0);
  }
  panel.reset();
  std::cout << "real init/store/recall, filter persistence, controller "
               "flush/readouts and FX diagnostics passed\n";
}
