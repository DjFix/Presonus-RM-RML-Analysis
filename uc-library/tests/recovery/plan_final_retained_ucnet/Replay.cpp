#include "presonus/noaa/ucnet_handler.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
#include <thread>
using namespace Presonus::UC;
using namespace Presonus::NOAA;
using namespace presonus::noaa;
struct Offline final : SpiServiceIO {
  int open(const char *, int) override { std::abort(); }
  int maxSpeed(int, std::uint32_t) override { std::abort(); }
  int transfer(int, const SpiTransfer &) override { std::abort(); }
  int close(int) override { std::abort(); }
  int errorNumber() override { std::abort(); }
  std::int64_t rawTicks() override { return 0; }
  void diagnostic(bool, const char *, int, bool) override { std::abort(); }
};
struct Clock final : presonus::dice::ResponseServices {
  std::int64_t clockRawTicks() override { return 0; }
  void pumpIdle(bool) override { std::abort(); }
  void sleepMilliseconds(std::uint32_t) override { std::abort(); }
  void timeoutNotice(bool, std::uint32_t, std::uint32_t) override {
    std::abort();
  }
};
struct OfflinePins final : presonus::surface_panel_port::InputPinIO {
  unsigned opened = 0, closed = 0;
  std::FILE *open(const char *, const char *) override {
    ++opened;
    return reinterpret_cast<std::FILE *>(std::uintptr_t(0x1000 + opened * 16));
  }
  int printPin(std::FILE *, const char *, int) override { return 1; }
  int close(std::FILE *) override {
    ++closed;
    return 0;
  }
  void formatPath(char *out, std::size_t n, const char *fmt, int pin) override {
    std::snprintf(out, n, fmt, pin);
  }
  std::size_t write(const void *, std::size_t, std::size_t n,
                    std::FILE *) override {
    return n;
  }
  int buffering(std::FILE *, char *, int, std::size_t) override { return 0; }
  void rewind(std::FILE *) override { std::abort(); }
  int flush(std::FILE *) override { std::abort(); }
  int get(std::FILE *) override { std::abort(); }
  void notify(Presonus::Panel::PinStateObserver *, int, int) override {
    std::abort();
  }
  void log(const char *) override { std::abort(); }
};

static int packetFail = -1;
static bool endpointFail, endpointCtorFail, capture;
static unsigned packets, endpointDeletes, queueDeletes, registrations;
static void *endpointAllocation;
static Packet *allocatedPackets[32]{};
static PacketQueue *incomingQueue, *outgoingQueue;
extern "C" void *__real__Znwm(std::size_t);
extern "C" void *__wrap__Znwm(std::size_t n) {
  if (capture && n == sizeof(DataPacket<200>)) {
    if (packetFail == 0) {
      packetFail = -1;
      throw std::bad_alloc();
    }
    if (packetFail > 0)
      --packetFail;
    ++packets;
  }
  if (capture && n == sizeof(DiceEndPoint) && endpointFail)
    throw std::bad_alloc();
  auto *p = __real__Znwm(n);
  if (capture && n == sizeof(DataPacket<200>))
    allocatedPackets[packets - 1] = static_cast<Packet *>(p);
  if (capture && n == sizeof(DiceEndPoint))
    endpointAllocation = p;
  return p;
}
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, std::size_t);
static void deleted(void *p) {
  if (capture && p == endpointAllocation) {
    ++endpointDeletes;
    endpointAllocation = nullptr;
  }
}
extern "C" void __wrap__ZdlPv(void *p) {
  deleted(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, std::size_t n) {
  deleted(p);
  __real__ZdlPvm(p, n);
}
extern "C" void
realEndpoint(DiceEndPoint *, DicePacketQueue &, DicePacketQueue &) asm(
    "__real__ZN8Presonus2UC12DiceEndPointC1ERNS0_15DicePacketQueueES3_");
extern "C" void
wrapEndpoint(DiceEndPoint *, DicePacketQueue &, DicePacketQueue &) asm(
    "__wrap__ZN8Presonus2UC12DiceEndPointC1ERNS0_15DicePacketQueueES3_");
extern "C" void wrapEndpoint(DiceEndPoint *p, DicePacketQueue &a,
                             DicePacketQueue &b) {
  if (capture && endpointCtorFail)
    throw std::bad_alloc();
  realEndpoint(p, a, b);
}
extern "C" void
realQueue(PacketQueue *) asm("__real__ZN8Presonus2UC11PacketQueueD2Ev");
extern "C" void
wrapQueue(PacketQueue *) asm("__wrap__ZN8Presonus2UC11PacketQueueD2Ev");
extern "C" void wrapQueue(PacketQueue *p) {
  if (capture) {
    assert(p == (queueDeletes == 0 ? outgoingQueue : incomingQueue));
    ++queueDeletes;
  }
  realQueue(p);
}
extern "C" void realRegister(TCardSPI *, ISysexReceiver *) asm(
    "__real__ZN8Presonus4NOAA8TCardSPI16registerReceiverEPNS0_"
    "14ISysexReceiverE");
extern "C" void wrapRegister(TCardSPI *, ISysexReceiver *) asm(
    "__wrap__ZN8Presonus4NOAA8TCardSPI16registerReceiverEPNS0_"
    "14ISysexReceiverE");
extern "C" void wrapRegister(TCardSPI *p, ISysexReceiver *r) {
  if (capture) {
    ++registrations;
    auto &s = static_cast<TCardUCNetHandler *>(r)->portableState();
    assert(!s.connection && !s.channel && !s.observedWord60 &&
           !s.observedTicks68 && !s.observedTicks70);
    assert(s.outgoing && s.outgoing != &s.incoming);
    incomingQueue = &s.incoming;
    outgoingQueue = s.outgoing;
  }
  realRegister(p, r);
}
extern "C" void
c1(TCardUCNetHandler *) asm("_ZN8Presonus4NOAA17TCardUCNetHandlerC1Ev");
extern "C" void
c2(TCardUCNetHandler *) asm("_ZN8Presonus4NOAA17TCardUCNetHandlerC2Ev");
int main(int argc, char **argv) {
  assert(argc == 5);
  static Offline io;
  static OfflinePins pins;
  setSpiServiceConstructionIO(&io);
  presonus::surface_panel_port::setInputPinConstructionIO(&pins);
  int warm = std::atoi(argv[2]), fail = std::atoi(argv[3]);
  if (warm & 1)
    TCardSPI::instance();
  if (warm & 2)
    DataPacketFactory<200>::instance().initializeReusablePool();
  packetFail = fail >= 0 && fail < 32 ? fail : -1;
  endpointFail = fail == 32;
  endpointCtorFail = fail == 33;
  alignas(TCardUCNetHandler) unsigned char storage[sizeof(TCardUCNetHandler)];
  auto *h = reinterpret_cast<TCardUCNetHandler *>(storage);
  capture = true;
  bool threw = false;
  try {
    if (std::string(argv[1]) == "C1")
      c1(h);
    else
      c2(h);
  } catch (const std::bad_alloc &) {
    threw = true;
  }
  capture = false;
  auto *spi = SpiServiceAccess::singleton();
  assert(spi);
  bool retained = SpiServiceAccess::state(*spi).receivers.contains(h);
  assert(retained);
  std::cout << packets << ' ' << threw << ' ' << queueDeletes << ' '
            << endpointDeletes << ' ' << registrations << ' ' << retained
            << '\n';
  // Failed construction intentionally leaves receiver registered. Remove only
  // in the test after recording the original application's retention.
  if (threw)
    spi->unRegisterReceiver(h);
  else {
    assert(h->portableOwnedEndpoint());
    bool missing = false;
    try {
      h->startup(1);
    } catch (const std::logic_error &) {
      missing = true;
    }
    assert(missing);
    h->~TCardUCNetHandler();
  }
  // Once flag must survive allocation failure; another initialization allocates
  // no packets. Reusable packets survive their actual queue/release lifecycle.
  packets = 0;
  packetFail = -1;
  endpointFail = endpointCtorFail = false;
  capture = true;
  DataPacketFactory<200>::instance().initializeReusablePool();
  capture = false;
  assert(packets == 0);
  std::thread unlockProbe(
      [] { DataPacketFactory<200>::instance().initializeReusablePool(); });
  unlockProbe.join();
  const unsigned expected =
      warm & 2 ? 32 : (fail >= 0 && fail < 32 ? fail : 32);
  Packet *pool[33]{};
  for (unsigned i = 0; i < expected; ++i) {
    pool[i] = DataPacketFactory<200>::instance().createPacket();
    assert(pool[i]->reusable && pool[i]->length == 0);
    if (!(warm & 2))
      assert(pool[i] == allocatedPackets[i]);
  }
  pool[expected] = DataPacketFactory<200>::instance().createPacket();
  assert(!pool[expected]->reusable);
  for (unsigned i = 0; i <= expected; ++i)
    DataPacketFactory<200>::instance().releasePacket(pool[i]);
  {
    TCardUCNetHandler first;
    TCardUCNetHandler second;
    auto &a = first.portableState();
    auto &b = second.portableState();
    assert(&a.incoming != &b.incoming && a.outgoing != b.outgoing);
    const char bytes[]{1, 2, 3};
    assert(a.channel->write(bytes, 3) == 3);
    assert(a.outgoing->getTotalBytes() == 3 && b.outgoing->isEmpty());
    assert(a.incoming.write(bytes, 3) == 3);
    char result[3]{};
    assert(a.channel->read(result, 3) == 3);
    assert(std::equal(result, result + 3, bytes));
    assert(b.incoming.isEmpty());
  }
}
