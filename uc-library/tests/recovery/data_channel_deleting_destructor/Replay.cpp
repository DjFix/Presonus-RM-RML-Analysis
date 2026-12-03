#include "presonus/uc/DataChannel.hpp"
#include "presonus/uc/DicePacketQueue.hpp"
#include <array>
#include <cstddef>
#include <cstdio>
#include <cstdlib>

namespace {
void *target = nullptr;
unsigned deletes = 0;
bool deleting = false;
void observe(void *p) {
  if (p == target) {
    if (!deleting)
      std::abort();
    ++deletes;
  }
}
void require(bool v) {
  if (!v)
    std::abort();
}
} // namespace
extern "C" void realDelete(void *) asm("__real__ZdlPv");
extern "C" void realSizedDelete(void *, std::size_t) asm("__real__ZdlPvm");
extern "C" void wrappedDelete(void *p) asm("__wrap__ZdlPv");
extern "C" void wrappedDelete(void *p) {
  observe(p);
  realDelete(p);
}
extern "C" void wrappedSizedDelete(void *p,
                                   std::size_t size) asm("__wrap__ZdlPvm");
extern "C" void wrappedSizedDelete(void *p, std::size_t size) {
  observe(p);
  realSizedDelete(p, size);
}
// Deliberate direct entry: this is the compiler-generated deleting variant,
// not a user-defined method or a call to a non-deleting destructor.
extern "C" void
exactD0(Presonus::UC::DataChannel *) asm("_ZN8Presonus2UC11DataChannelD0Ev");
int main() {
  Presonus::UC::DataPacketFactory<200> factory(
      Presonus::UC::PacketStorageTag{});
  Presonus::UC::PacketQueue incoming(factory), outgoing(factory);
  const std::array<char, 3> in{1, 2, 3}, out{4, 5, 6};
  std::array<char, 3> got{};
  require(incoming.write(in.data(), 3) == 3);
  require(outgoing.write(out.data(), 3) == 3);
  auto *channel = new Presonus::UC::DataChannel(incoming, outgoing);
  target = channel;
  deleting = true;
  exactD0(channel);
  deleting = false;
  require(deletes == 1);
  target = nullptr;
  // No read of freed channel storage. The production-owned queues remain live.
  require(incoming.getTotalBytes() == 3 && outgoing.getTotalBytes() == 3);
  require(incoming.read(got.data(), 3) == 3 && got == in);
  require(outgoing.read(got.data(), 3) == 3 && got == out);
  require(incoming.write(out.data(), 3) == 3);
  require(incoming.read(got.data(), 3) == 3 && got == out);
  require(outgoing.write(in.data(), 3) == 3);
  require(outgoing.read(got.data(), 3) == 3 && got == in);
  std::puts("exact DataChannel D0: one real target deallocation; borrowed "
            "queues survive");
}
