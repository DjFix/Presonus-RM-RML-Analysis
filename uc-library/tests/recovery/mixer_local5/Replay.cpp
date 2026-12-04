#ifdef NDEBUG
#error "Mixer local5 replay requires active assertions"
#endif
#include "core/portable/corefile.h"
#include "core/portable/coreparams.h"
#include "core/portable/corepersistence.h"
#include "core/portable/coreworker.h"
#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <new>
#include <string>
using namespace Core;
using namespace Core::Portable;
static BackgroundTask *task;
static FileIOCompletionHandler *handler;
static void *watched;
static unsigned frees;
static void marker() {}
void operator delete(void *p) noexcept {
  if (p && p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" FileIOTaskID wrapExternal(
    FileIOManager *, BackgroundTask *t, const char *filename,
    FileIOCompletionHandler *h,
    bool) asm("__wrap__ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_"
              "14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb");
extern "C" FileIOTaskID wrapExternal(FileIOManager *, BackgroundTask *t,
                                     const char *filename,
                                     FileIOCompletionHandler *h, bool) {
  assert(std::strcmp(filename, "presets/scene/result.scene") == 0);
  task = t;
  handler = h;
  return reinterpret_cast<void *>(1);
}
extern "C" FileIOTaskID
wrapSave(const char *, const Attributes &, FileIOCompletionHandler *h,
         Archiver::Format, FileStorageContext::Mode,
         int) asm("__wrap__"
                  "ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_"
                  "10AttributesEPNS0_23FileIOCompletionHandlerENS0_"
                  "8Archiver6FormatENS0_18FileStorageContext4ModeEi");
extern "C" FileIOTaskID wrapSave(const char *, const Attributes &,
                                 FileIOCompletionHandler *h, Archiver::Format,
                                 FileStorageContext::Mode, int) {
  handler = h;
  return reinterpret_cast<void *>(1);
}
struct Parameters : Component {
  unsigned saves = 0;
  bool save(OutputStorage &storage) const override {
    ++const_cast<Parameters *>(this)->saves;
    return Component::save(storage);
  }
  void add(Parameter *p) { paramList.add(p); }
};
int main(int argc, char **argv) {
  assert(argc == 4);
  const std::string kind = argv[1];
  const auto offset = std::strtoull(argv[2], nullptr, 16);
  const bool deleting = std::atoi(argv[3]) != 0;
  Parameters parameters;
  parameters.setName("channel");
  const ParamInfo parameterInfo = PARAM_STRING(9, "gain", PARAM_STORABLE);
  auto *value = new StringParam(parameterInfo);
  value->fromString("stored", false);
  parameters.add(value);
  Presonus::Mixer::MixerComponentBase mixer;
  unsigned completed = 0, cascade = 0, configured = 0;
  mixer.sourcePortUseLegacySavePolicies();
  mixer.saveServices.parameters = &parameters;
  mixer.saveServices.inspectCache = [](const FileName &) {
    Presonus::Mixer::MixerComponentBase::CacheInfo c;
    c.directory = "cache";
    c.itemCount = 3;
    return c;
  };
  auto &manager = Presonus::Panel::PresetNameManager::instance();
  manager.registerPresetType("scene", 's', "local", 8, 0, nullptr, 0);
  manager.registerPresetType("channel", 'c', "local", 8, 0, nullptr, 0);
  assert(
      std::strcmp(
          mixer.findLocalFile(ConstString("presets/scene/result.scene")).str(),
          "local/result.scene") == 0);
  mixer.saveServices.saveFlags = [](int, Component *) { return 0; };
  mixer.saveServices.configureStorage = [&](OutputStorage &, int flags) {
    assert(flags == 0);
    ++configured;
  };
  mixer.saveServices.completed = [&](FileName f, const char *name,
                                     const char *type, int count) {
    assert(std::strcmp(f.str(), "presets/scene/result.scene") == 0);
    assert(std::strcmp(name, "cache") == 0);
    assert(std::strcmp(type, "scene") == 0 && count == 3 && cascade == 0);
    ++completed;
  };
  mixer.saveServices.cascadePresetStored = [&](const char *type, int count) {
    assert(completed == 1 && std::strcmp(type, "scene") == 0 && count == 3);
    ++cascade;
  };
  Dl_info info{};
  assert(dladdr(reinterpret_cast<void *>(&marker), &info));
  auto address = reinterpret_cast<std::uintptr_t>(info.dli_fbase) + offset;
  if (kind == "preset") {
    // lookupChild must return a real child for the production preset path.
    Parameters parent;
    parent.addChild(&parameters);
    mixer.saveServices.parameters = &parent;
    assert(mixer.savePreset(FileName("presets/channel/result.channel"),
                            "Display", ConstString("channel")));
    parent.removeChild(&parameters);
  } else {
    assert(mixer.saveScene(FileName("presets/scene/result.scene"), "ignored",
                           true));
    assert(task && handler);
    if (kind == "work")
      reinterpret_cast<void (*)(void *)>(address)(task);
    else
      task->work();
    assert(parameters.saves == 1 && configured == 1);
    if (kind == "callback")
      reinterpret_cast<void (*)(void *, const char *)>(address)(
          handler, "presets/scene/result.scene");
    else
      handler->onSaveFileCompleted("presets/scene/result.scene");
    assert(completed == 1 && cascade == 1);
  }
  if (kind == "work" || kind == "callback") {
    delete task;
    delete handler;
    FileIOManager::instance().terminate();
    std::cout << "{\"target_executed\":true,\"work_saves\":1,\"completion_"
                 "calls\":1}\n";
    return 0;
  }
  void *object =
      kind == "task" ? static_cast<void *>(task) : static_cast<void *>(handler);
  assert(object);
  auto entry = reinterpret_cast<void (*)(void *)>(address);
  // The receiver comes from the real production savePreset/saveScene local
  // class, retained as its actual public provider base pointer. Compare the
  // selected executable symbol entry with the live destructor vtable slot.
  auto table = *reinterpret_cast<void ***>(object);
  assert(table[deleting ? 1 : 0] == reinterpret_cast<void *>(address));
  watched = object;
  frees = 0;
  entry(object);
  assert(frees == (deleting ? 1U : 0U));
  if (!deleting)
    ::operator delete(
        object); // separate host cleanup after D1/D2, not D0 evidence
  assert(frees == 1);
  watched = nullptr;
  if (kind == "task")
    delete handler;
  else if (task)
    delete task;
  FileIOManager::instance().terminate();
  std::cout << "{\"target_executed\":true,\"delete_during_variant\":"
            << (deleting ? 1 : 0) << ",\"work_saves\":" << parameters.saves
            << ",\"completion_calls\":" << completed << "}\n";
}
