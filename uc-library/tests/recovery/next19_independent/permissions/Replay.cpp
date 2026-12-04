#if defined(NDEBUG)
#error "Canonical replay requires active assertions: effective -UNDEBUG"
#endif
#include "core/portable/coreparams.h"
#include "core/portable/corepersistence.h"
#include "core/portable/coreworker.h"
#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/mixer/PermissionsComponent.hpp"
#include <cassert>
#include <chrono>
#include <filesystem>
#include <iostream>
#include <string>
#include <thread>
#include <vector>
using namespace Core;
using namespace Core::Portable;
static std::vector<std::string> events;
static std::string expected, expectedPath;
static int saves;
struct Observer : ParamObserverBase {
  std::vector<int> messages;
  void paramChanged(Parameter *p, int msg) override {
    messages.push_back(msg);
    assert(msg == Parameter::kChanged);
    assert(StringParam::cast(p)->getText() == expected.c_str());
    events.emplace_back("changed");
  }
};
extern "C" FileIOTaskID
realSave(const char *, const Attributes &, FileIOCompletionHandler *,
         Archiver::Format, FileStorageContext::Mode,
         int) asm("__real__"
                  "ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_"
                  "10AttributesEPNS0_23FileIOCompletionHandlerENS0_"
                  "8Archiver6FormatENS0_18FileStorageContext4ModeEi");
extern "C" FileIOTaskID
wrapSave(const char *, const Attributes &, FileIOCompletionHandler *,
         Archiver::Format, FileStorageContext::Mode,
         int) asm("__wrap__"
                  "ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_"
                  "10AttributesEPNS0_23FileIOCompletionHandlerENS0_"
                  "8Archiver6FormatENS0_18FileStorageContext4ModeEi");
extern "C" FileIOTaskID wrapSave(const char *path, const Attributes &attrs,
                                 FileIOCompletionHandler *handler,
                                 Archiver::Format format,
                                 FileStorageContext::Mode mode, int estimate) {
  assert(expectedPath == path && handler == nullptr);
  assert(mode == FileStorageContext::kCopy);
  auto *value = attrs.lookup("access_code");
  assert(value && value->getType() == AttributeValue::kString);
  const char *text = value->getString();
  assert(expected == (text ? text : ""));
  events.emplace_back("save");
  ++saves;
  return realSave(path, attrs, handler, format, mode, estimate);
}
struct Parameters : Component {
  void add(Parameter *p) { paramList.add(p); }
};
int main(int argc, char **argv) {
  assert(argc == 2);
  const std::string root = argv[1];
  assert(!std::filesystem::exists(root));
  std::filesystem::create_directories(root);
  const std::vector<std::pair<std::string, std::string>> cases = {
      {"changed", "12345"}, {"12345", "12345"},
      {"nonempty", ""},     {"", ""},
      {"", "12345"},        {std::string(127, 'X'), "password"}};
  int count = 0;
  for (const auto &[initial, defaults] : cases) {
    const ParamInfo info = PARAM_STRING(4, "access_code", 0);
    // Independent pinned-source oracle; no reconstructed implementation used.
    StringParam oracle(info);
    oracle.setDefaultText(defaults.c_str());
    oracle.fromString(initial.c_str(), false);
    oracle.resetValue(false);
    expected = oracle.getText().str();
    assert(expected == defaults);
    Parameters parameters;
    auto *code = new StringParam(info);
    code->setDefaultText(defaults.c_str());
    code->fromString(initial.c_str(), false);
    parameters.add(code);
    assert(parameters.getParameterByTag(4) == code);
    assert(StringParam::cast(code) == code);
    Presonus::Mixer::MixerComponentBase mixer;
    const auto folder = "case" + std::to_string(count);
    const auto dataRoot = root + "/";
    mixer.applicationDataRoot = dataRoot.c_str();
    mixer.deviceDataFolder = folder.c_str();
    Presonus::Mixer::PermissionsBindings bindings;
    bindings.accessCodeParameters = &parameters;
    bindings.mixer = &mixer;
    Presonus::Mixer::PermissionsComponent permissions(bindings);
    expectedPath = root + "/presonus/" + folder + "/permissions/access.code";
    Observer observer;
    code->addObserver(&observer);
    events.clear();
    const auto before = saves;
    permissions.resetPermissionsPW();
    assert(code->getText() == expected.c_str());
    assert(saves == before + 1);
    if (initial == defaults)
      assert(events == std::vector<std::string>{"save"});
    else
      assert((events == std::vector<std::string>{"changed", "save"}));
    // Real provider copied the serialized state; later changes cannot alter it.
    code->removeObserver(&observer);
    code->fromString("mutation-after-request", false);
    const auto deadline =
        std::chrono::steady_clock::now() + std::chrono::seconds(10);
    bool loaded = false;
    do {
      Attributes attrs(AttributeAllocator::getDefault());
      if (ArchiveUtils::loadFromFile(attrs, expectedPath.c_str())) {
        auto *value = attrs.lookup("access_code");
        assert(value && value->getType() == AttributeValue::kString);
        const char *text = value->getString();
        assert(expected == (text ? text : ""));
        loaded = true;
      } else {
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
      }
      assert(std::chrono::steady_clock::now() < deadline);
    } while (!loaded);
    ++count;
  }
  FileIOManager::instance().terminate();
  std::cout << "PASS resetPermissionsPW " << count
            << " cases: real StringParam oracle/reset, ordered observer/save, "
               "actual async copy persisted access_code\n";
}
