#include "core/portable/corefile.h"
#include "core/portable/corepersistence.h"
#include "core/portable/corezipstream.h"
#include "core/public/corememstream.h"
#include "presonus/FileMuteGroup.hpp"
#include "presonus/application/BackgroundFileWriter.hpp"
#include "presonus/mixer/MixerComponentBase.hpp"
#include <atomic>
#include <chrono>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <new>
#include <stdexcept>
#include <thread>
#include <vector>

static std::atomic<void *> watchedReceiver{nullptr};
static std::atomic<int> receiverDeletes{0};
void operator delete(void *pointer) noexcept {
  if (pointer && pointer == watchedReceiver.load())
    ++receiverDeletes;
  std::free(pointer);
}
using namespace Core::Portable;
namespace {
void check(bool value, const char *message) {
  if (!value)
    throw std::runtime_error(message);
}
std::string fencePath;
struct FenceCompletion : FileIOCompletionHandler {
  bool &done;
  explicit FenceCompletion(bool &done) : done(done) {}
  void onLoadFileCompleted(Core::IO::MemoryStream *data,
                           const char *) override {
    check(data && data->getBytesWritten() == 5, "FIFO load-fence payload");
    done = true;
  }
};
void drain() {
  auto &io = FileIOManager::instance();
  bool done = false;
  const auto id = io.addLoadTask(fencePath.c_str(), new FenceCompletion(done));
  check(id != nullptr, "actual provider fence task ID");
  const auto deadline =
      std::chrono::steady_clock::now() + std::chrono::seconds(10);
  while (!done || io.hasTasks()) {
    check(std::chrono::steady_clock::now() < deadline,
          "async provider timeout");
    io.idle();
    std::this_thread::sleep_for(std::chrono::milliseconds(1));
  }
  io.idle();
}
struct Tree : Component {
  bool fail = false;
  mutable int saves = 0;
  bool save(OutputStorage &storage) const override {
    ++saves;
    return !fail && Component::save(storage);
  }
};
struct RecordingParam : NumericParam {
  using NumericParam::NumericParam;
  bool record = false;
  Presonus::FileMuteGroup *group = nullptr;
  bool sawStoring = false;
  std::vector<std::pair<float, bool>> sets;
  void setValue(float value, bool edit) override {
    if (record) {
      sets.emplace_back(value, edit);
      sawStoring = group && group->storing_;
    }
    NumericParam::setValue(value, edit);
  }
};
static const ParamInfo channelInfo[] = {
    PARAM_TOGGLE(1, "mute", 0, nullptr, PARAM_STORABLE),
    PARAM_FLOAT(2, "gain", 0, 1, .5, .1, nullptr, 0, 0, PARAM_STORABLE)};
static const ParamInfo controlInfo[] = {
    PARAM_TOGGLE(3, "active", 0, nullptr, 0)};
void muteCases(const std::filesystem::path &directory) {
  for (int mask = 0; mask < 4; ++mask) {
    Tree root;
    auto *parent = new Component("inputs");
    root.addChild(parent);
    auto *a = new Component("one"), *b = new Component("two");
    parent->addChild(a);
    parent->addChild(b);
    a->addParameters(channelInfo, 2);
    b->addParameters(channelInfo, 2);
    auto *pa = a->getParameterByTag(1), *pb = b->getParameterByTag(1);
    pa->setValue(mask & 1 ? 1.f : 0.f, false);
    pb->setValue(mask & 2 ? 1.f : 0.f, false);
    RecordingParam control(controlInfo[0]);
    Presonus::Mixer::MixerComponentBase mixer;
    mixer.saveServices.parameters = &root;
    presonus::mute_group_port::MixerData data;
    data.channels.add({"inputs", "one", pa});
    data.channels.add({"inputs", "two", pb});
    const auto path =
        (directory / ("mute-" + std::to_string(mask) + ".json")).string();
    Presonus::FileMuteGroup group(FileName(path.c_str()), &control, mixer);
    group.portableBindMixerData(data);
    control.group = &group;
    group.portableSetReactivation(true);
    Presonus::MuteGroupBase &dispatch = group;
    control.record = true;
    dispatch.store();
    control.record = false;
    drain();
    check(control.sets.size() == 1 && control.sets[0].first == 1.f &&
              control.sets[0].second,
          "native parameter-set arguments");
    check(control.sawStoring && !group.storing_, "native storing interval");
    std::cout << "MUTE " << mask << " 1 1 1065353216 1\n";
    check(root.saves == 1, "actual parameter tree save dispatch");
    check(control.getValue() == 1.f, "native parameter activation");
    check(group.portableMemberCount() ==
              ((mask & 1 ? 1 : 0) + (mask & 2 ? 1 : 0)),
          "actual cacheMutes members");
    DefaultAllocatedAttributes attributes;
    check(ArchiveUtils::loadFromFile(attributes, path.c_str(), Archiver::kJSON),
          "actual background JSON serialization");
    const auto *inputs = attributes.getAttributes("inputs");
    check(inputs, "saved input tree");
    for (int i = 0; i < 2; ++i) {
      const auto *child = inputs->getAttributes(i ? "two" : "one");
      check(child, "saved channel tree");
      check(child->lookup("gain") == nullptr, "real mute-only filter");
      check((child->lookup("mute") != nullptr) == ((mask & (1 << i)) != 0),
            "real positive mute filter");
    }
    control.setValue(0.f, false);
    check(control.getValue() == 1.f && !group.portableReactivation(),
          "existing observer reactivation preserved");
    root.fail = true;
    control.setValue(0.f, false);
    const auto before = std::filesystem::last_write_time(path);
    control.sets.clear();
    control.record = true;
    dispatch.store();
    drain();
    control.record = false;
    check(control.sets.empty(), "native failed tree skips parameter set");
    std::cout << "MUTE " << mask << " 0 1 0 0\n";
    check(control.getValue() == 0.f && root.saves == 2,
          "native failed-tree no activation");
    check(std::filesystem::last_write_time(path) == before,
          "failed tree queues no save");
    group.activate();
    check(group.portableMemberCount() ==
              ((mask & 1 ? 1 : 0) + (mask & 2 ? 1 : 0)),
          "existing activate/cache path preserved");
  }
  presonus::mute_group_port::State state;
  Presonus::MuteGroupBase base(state);
  base.store();
  check(base.portableMemberCount() == 0, "effect-free base store");
}
struct TrackedStream : Core::IO::MemoryStream {
  int &destructions;
  int &finalBufferSize;
  bool fail = false;
  TrackedStream(int &destructions, int &finalBufferSize)
      : destructions(destructions), finalBufferSize(finalBufferSize) {}
  ~TrackedStream() override {
    ++destructions;
    finalBufferSize = getBuffer().getSize();
  }
  int writeBytes(const void *bytes, int count) override {
    return fail ? -1 : MemoryStream::writeBytes(bytes, count);
  }
};
void writerCases(const std::filesystem::path &directory) {
  for (int success = 0; success < 2; ++success)
    for (int mode = 0; mode < 2; ++mode)
      for (int length : {0, 3, 4000}) {
        int destructions = 0, finalBuffer = -1;
        auto *stream = new TrackedStream(destructions, finalBuffer);
        const auto path =
            (directory / ("writer-" + std::to_string(success) + "-" +
                          std::to_string(mode) + "-" + std::to_string(length)))
                .string();
        auto *writer =
            new BackgroundFileWriter(stream, FileName(path.c_str()), mode != 0);
        watchedReceiver = writer;
        receiverDeletes = 0;
        std::string payload(length, 'x');
        if (success) {
          Core::IO::MemoryStream data;
          if (mode) {
            Core::IO::MemoryStream plain;
            plain.writeBytes(payload.data(), length);
            if (length == 0) {
              ZlibCompressorStream compressor(&data);
              check(compressor.flush(),
                    "pinned empty compressed fixture flush");
            } else
              check(FileStorageContext::getMainThreadInstance().compress(data,
                                                                         plain),
                    "pinned compression fixture");
          } else
            data.writeBytes(payload.data(), length);
          Presonus::UC::FileDataEvent event;
          check(data.getBytesWritten() <= event.data.size(),
                "bounded original event capacity");
          event.count = static_cast<unsigned short>(data.getBytesWritten());
          if (event.count)
            std::memcpy(event.data.data(), data.getBuffer().getAddress(),
                        event.count);
          check(writer->writeData(event), "actual FileWriter positive write");
          event.partBits = 2;
          check(writer->writeData(event),
                "actual FileWriter rejected part preserves success");
        }
        writer->finish();
        check(destructions == 1 && receiverDeletes == 1,
              "actual finish deletes source and receiver");
        watchedReceiver = nullptr;
        if (success)
          check(finalBuffer == 0,
                "actual MemoryStream.take moved source ownership");
        drain();
        check(std::filesystem::exists(path) == bool(success),
              "native success controls actual save");
        if (success) {
          auto *loaded = FileUtils::loadFile(path.c_str());
          check(loaded && loaded->getBytesWritten() == payload.size(),
                "actual copied/decompressed output length");
          if (length)
            check(std::memcmp(loaded->getBuffer().getAddress(), payload.data(),
                              length) == 0,
                  "actual copied/decompressed output bytes");
          delete loaded;
        }
        std::cout << "WRITER " << success << ' ' << mode << ' ' << length << ' '
                  << destructions << ' ' << receiverDeletes << '\n';
      }
  for (int variant = 0; variant < 2; ++variant) {
    int destructions = 0, finalBuffer = -1;
    auto *stream = new TrackedStream(destructions, finalBuffer);
    void *allocation = std::malloc(sizeof(BackgroundFileWriter));
    check(allocation != nullptr, "placement storage");
    auto *writer = new (allocation)
        BackgroundFileWriter(stream, FileName("unused"), false);
    watchedReceiver = allocation;
    receiverDeletes = 0;
    if (variant)
      writer->~BackgroundFileWriter();
    else
      delete static_cast<Presonus::UC::FileRequestHandler *>(writer);
    check(destructions == 1 && receiverDeletes == (variant ? 0 : 1),
          "actual D1/D0 lifetime and unsized deallocation");
    std::cout << "DTOR " << variant << ' ' << destructions << ' '
              << receiverDeletes << '\n';
    watchedReceiver = nullptr;
    if (variant)
      std::free(allocation);
  }
  int destructions = 0, finalBuffer = -1;
  auto *stream = new TrackedStream(destructions, finalBuffer);
  const auto failurePath = (directory / "negative-write").string();
  auto *writer =
      new BackgroundFileWriter(stream, FileName(failurePath.c_str()), false);
  Presonus::UC::FileDataEvent event;
  event.count = 1;
  check(writer->writeData(event), "initial write success");
  stream->fail = true;
  check(!writer->writeData(event), "actual negative write resets success");
  writer->finish();
  drain();
  check(destructions == 1 && !std::filesystem::exists(failurePath),
        "negative write prevents actual save");
}
} // namespace
int main(int argc, char **argv) {
  try {
    check(argc == 2, "scratch directory argument required");
    const std::filesystem::path directory(argv[1]);
    check(!std::filesystem::exists(directory),
          "fresh scratch directory required");
    std::filesystem::create_directories(directory);
    fencePath = (directory / "fence.bin").string();
    Core::IO::MemoryStream fence;
    fence.writeBytes("fence", 5);
    check(FileUtils::saveFile(fencePath.c_str(), fence),
          "create FIFO load-fence file");
    muteCases(directory);
    writerCases(directory);
    FileIOManager::instance().terminate();
    std::cout << "PASS: real CCL mute-tree serialization, async files, "
                 "observer, failed save and base dispatch\n";
    return 0;
  } catch (const std::exception &e) {
    std::cerr << e.what() << '\n';
    FileIOManager::instance().terminate();
    return 1;
  }
}
