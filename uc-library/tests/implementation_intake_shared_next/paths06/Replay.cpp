#include "core/portable/coreparams.h"
#include "core/portable/corepersistence.h"
#include "core/portable/coreworker.h"
#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/mixer/PermissionsComponent.hpp"
#include <cassert>
#include <chrono>
#include <cstring>
#include <iomanip>
#include <iostream>
#include <string>
#include <sys/stat.h>
#include <thread>
#include <vector>
using namespace Core;
using namespace Core::Portable;
static std::vector<std::string> directories;
static unsigned saves;
extern "C" int __real_mkdir(const char *, mode_t);
extern "C" int __wrap_mkdir(const char *p, mode_t mode) {
  directories.emplace_back(p);
  return __real_mkdir(p, mode);
}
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
extern "C" FileIOTaskID wrapSave(const char *filename, const Attributes &attrs,
                                 FileIOCompletionHandler *handler,
                                 Archiver::Format format,
                                 FileStorageContext::Mode mode, int estimate) {
  ++saves;
  assert(handler == nullptr && mode == FileStorageContext::kCopy);
  return realSave(filename, attrs, handler, format, mode, estimate);
}
struct Parameters : Component {
  void add(Parameter *p) { paramList.add(p); }
};
int main(int argc, char **argv) {
  assert(argc >= 2);
  const std::string mode = argv[1];
  if (mode == "ctor" || mode == "descend" || mode == "append") {
    assert(argc >= 3);
    FileName f(argv[2]);
    if (mode == "descend")
      f.descend(argv[3]);
    if (mode == "append")
      f.append(argv[3]);
    std::cout << f.str();
    return 0;
  }
  assert(argc == 5);
  Presonus::Mixer::MixerComponentBase mixer;
  mixer.applicationDataRoot = "ROOT";
  mixer.deviceDataFolder = argv[2];
  Parameters parameters;
  const ParamInfo info = PARAM_STRING(4, "accessCode", 0);
  auto *code = new StringParam(info);
  code->fromString(argv[4], false);
  if (mode != "missing")
    parameters.add(code);
  Presonus::Mixer::PermissionsBindings bindings;
  bindings.accessCodeParameters = &parameters;
  bindings.mixer = &mixer;
  Presonus::Mixer::PermissionsComponent permissions(bindings);
  struct Guarded {
    std::uint32_t before = 0x12345678;
    FileName value;
    std::uint32_t after = 0x87654321;
  } guarded;
  FileName &path = guarded.value;
  std::memset(path.getBuffer(), 0x5a, path.getSize());
  if (mode == "path")
    path =
        mixer.getDataDir(std::strcmp(argv[3], "NULL") == 0 ? nullptr : argv[3]);
  else if (mode == "access")
    permissions.getAccessCodeFileName(path);
  else {
    permissions.saveAccessCode();
    code->fromString("mutated-after-save", false);
    if (mode != "missing") {
      permissions.getAccessCodeFileName(path);
      const auto deadline =
          std::chrono::steady_clock::now() + std::chrono::seconds(10);
      for (;;) {
        Attributes loaded(AttributeAllocator::getDefault());
        if (ArchiveUtils::loadFromFile(loaded, path.str()))
          break;
        assert(std::chrono::steady_clock::now() < deadline);
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
      }
      FileIOManager::instance().terminate();
    } else {
      assert(saves == 0);
      delete code;
      path = "";
    }
  }
  assert(guarded.before == 0x12345678 && guarded.after == 0x87654321);
  assert(std::memchr(path.str(), 0, 256));
  std::cout << "{\"path\":" << std::quoted(path.str()) << ",\"saves\":" << saves
            << ",\"directories\":[";
  for (std::size_t i = 0; i < directories.size(); ++i) {
    if (i)
      std::cout << ',';
    std::cout << std::quoted(directories[i]);
  }
  std::cout << "],\"tail\":[";
  const auto length = std::strlen(path.str());
  for (std::size_t i = length + 1; i < 256; ++i) {
    if (i != length + 1)
      std::cout << ',';
    std::cout << static_cast<unsigned>(
        static_cast<unsigned char>(path.getBuffer()[i]));
  }
  std::cout << "]}\n";
}
