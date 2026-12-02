#include "presonus/uc/file_services.hpp"
#include "presonus/uc/file_transfer_manager.hpp"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <stdexcept>

using namespace Presonus::UC;
namespace presonus::uc {
struct FileTransferManagerStateAccess {
  static auto &list(FileTransferManager &m) { return m.transfers_; }
};
} // namespace presonus::uc
struct Gateway : Core::Portable::Singleton<FileTransferManager> {
  static void set(FileTransferManager *p) { theInstance = p; }
  static FileTransferManager *get() { return theInstance; }
};
struct Nodes : Core::ListIterator<FileTransfer *> {
  explicit Nodes(const Core::LinkedList<FileTransfer *> &l)
      : Core::ListIterator<FileTransfer *>(l) {}
  using Core::ListIterator<FileTransfer *>::nextLink;
};
struct Handler : IFileRequestHandler {
  int finishes = 0;
  bool readData(FileDataEvent &) override {
    throw std::runtime_error("unexpected read");
  }
  bool writeData(const FileDataEvent &) override {
    throw std::runtime_error("unexpected write");
  }
  void finish() override { ++finishes; }
};
struct Sink : presonus::uc::TransferManagerTransferSink {
  int requests = 0, reports = 0;
  void sendAbort(const FileAbortEvent &, int) override {
    throw std::runtime_error("unexpected abort");
  }
  void report(presonus::uc::FileTransferReport, std::uint32_t, std::uint32_t,
              std::uint32_t) override {
    ++reports;
  }
  void sendRequest(const FileRequestEvent &, int) override { ++requests; }
  void sendData(const FileDataEvent &, int) override {
    throw std::runtime_error("unexpected data");
  }
  void sendRate(const FileDataRateEvent &, int) override {
    throw std::runtime_error("unexpected rate");
  }
};
static bool tracking = false;
static void *managerAddress = nullptr;
static void *handlerAddress = nullptr;
static std::array<void *, 2> nodeAddresses{}, transferAddresses{};
static std::array<int, 16> events{};
static unsigned eventCount = 0, unexpected = 0;
static void record(void *p, bool array) {
  if (!tracking || !p)
    return;
  if (eventCount == events.size())
    std::abort();
  int event = -1;
  if (p == managerAddress)
    event = 30;
  if (p == handlerAddress)
    event = 41;
  for (unsigned i = 0; i < nodeAddresses.size(); ++i)
    if (p == nodeAddresses[i])
      event = 10 + i;
  for (void *v : transferAddresses)
    if (v && p == v)
      event = 40;
  if (array)
    event = 20;
  if (event < 0) {
    ++unexpected;
    return;
  }
  events[eventCount++] = event;
}
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
extern "C" void __real__ZdaPv(void *);
extern "C" void __real__ZdaPvm(void *, std::size_t);
static unsigned depth = 0;
extern "C" void __wrap__ZdlPv(void *p) {
  if (depth++ == 0)
    record(p, false);
  __real__ZdlPv(p);
  --depth;
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  if (depth++ == 0)
    record(p, false);
  __real__ZdlPvm(p, n);
  --depth;
}
extern "C" void __wrap__ZdaPv(void *p) {
  if (depth++ == 0)
    record(p, true);
  __real__ZdaPv(p);
  --depth;
}
extern "C" void __wrap__ZdaPvm(void *p, std::size_t n) {
  if (depth++ == 0)
    record(p, true);
  __real__ZdaPvm(p, n);
  --depth;
}
extern "C" void d0(void *) asm("_ZN8Presonus2UC19FileTransferManagerD0Ev");
extern "C" void d1(void *) asm("_ZN8Presonus2UC19FileTransferManagerD1Ev");
extern "C" void d2(void *) asm("_ZN8Presonus2UC19FileTransferManagerD2Ev");
extern "C" std::int64_t __wrap__ZN8presonus4dice19packetClockRawTicksEv() {
  return 1000000000;
}
static void require(bool good, const char *why) {
  if (!good)
    throw std::runtime_error(why);
}
int main() {
  try {
    for (int role = 0; role < 2; ++role)
      for (int variant = 0; variant < 3; ++variant)
        for (int count = 0; count <= 2; ++count)
          for (int current = 0; current < 2; ++current) {
            Sink sink;
            auto *heapHandler = new Handler;
            Handler &handler = *heapHandler;
            handlerAddress = heapHandler;
            auto *m = new FileTransferManager(
                sink, role ? presonus::uc::TransferManagerImageRole::RM
                           : presonus::uc::TransferManagerImageRole::CS18);
            auto *other = new FileTransferManager(sink);
            transferAddresses.fill(nullptr);
            nodeAddresses.fill(nullptr);
            for (int i = 0; i < count; ++i) {
              FileRequestEvent request;
              request.header.routeA = 11;
              request.header.routeB = 22;
              request.idBits = 77;
              int result = i == 0 ? m->sendRequest(request, &handler, 0)
                                  : m->acceptRequest(&handler, 0, request);
              require(result == 0, "production insertion failed");
            }
            auto &list = presonus::uc::FileTransferManagerStateAccess::list(*m);
            require(list.count() == count, "production count mismatch");
            Core::ListIterator<FileTransfer *> values(list);
            Nodes nodes(list);
            for (int i = 0; i < count; ++i) {
              transferAddresses[i] = values.next();
              nodeAddresses[i] = nodes.nextLink();
            }
            Gateway::set(current ? m : other);
            managerAddress = m;
            eventCount = unexpected = 0;
            events.fill(0);
            tracking = true;
            if (variant == 0)
              d0(m);
            else if (variant == 1)
              d1(m);
            else
              d2(m);
            tracking = false;
            require(Gateway::get() == (current ? nullptr : other),
                    "singleton mismatch");
            require(handler.finishes == 0,
                    "manager deleted retained transfer pointee");
            require(unexpected == 0, "unclassified delete");
            require(eventCount ==
                        static_cast<unsigned>(count + 1 + (variant == 0)),
                    "delete count mismatch");
            for (int i = 0; i < count; ++i)
              require(events[i] == 10 + i, "node order mismatch");
            require(events[count] == 20,
                    "vector storage cleanup order mismatch");
            if (variant == 0)
              require(events[count + 1] == 30, "D0 deallocation missing");
            std::printf("%d %d %d %d|", role, variant, count, current);
            for (unsigned i = 0; i < eventCount; ++i)
              std::printf("%s%d", i ? "," : "", events[i]);
            std::printf("|%d|%d|%d|%d\n", current, handler.finishes,
                        sink.requests, sink.reports);
            // Outside observation: source-provider list is nonowning; caller
            // cleans retained transfers.
            for (int i = 0; i < count; ++i)
              delete static_cast<FileTransfer *>(transferAddresses[i]);
            require(handler.finishes == count,
                    "retained pointees invalid after manager destruction");
            if (variant != 0)
              ::operator delete(m);
            Gateway::set(nullptr);
            delete other;
            delete heapHandler;
          }
    return 0;
  } catch (const std::exception &e) {
    tracking = false;
    std::fprintf(stderr, "%s\n", e.what());
    return 1;
  }
}
