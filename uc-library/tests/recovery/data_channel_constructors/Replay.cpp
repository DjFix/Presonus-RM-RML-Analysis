#include "presonus/uc/DataChannel.hpp"
#include "presonus/uc/DicePacketQueue.hpp"
#include <array>
#include <stdexcept>
void require(bool v) {
  if (!v)
    throw std::runtime_error("constructor binding");
}
struct Derived : Presonus::UC::DataChannel {
  using DataChannel::DataChannel;
};
int main() {
  Presonus::UC::DataPacketFactory<200> factory(
      Presonus::UC::PacketStorageTag{});
  for (int derived = 0; derived != 2; ++derived) {
    Presonus::UC::PacketQueue incoming(factory), outgoing(factory);
    std::array<char, 3> in{1, 2, 3}, out{4, 5, 6}, got{};
    require(incoming.write(in.data(), 3) == 3);
    require(outgoing.write(out.data(), 3) == 3);
    auto exercise = [&](Presonus::UC::DataChannel &channel) {
      require(incoming.getTotalBytes() == 3 && outgoing.getTotalBytes() == 3);
      require(channel.read(got.data(), 3) == 3 && got == in);
      require(outgoing.getTotalBytes() == 3);
      require(channel.write(in.data(), 3) == 3);
    };
    if (derived) {
      Derived channel(incoming, outgoing);
      exercise(channel);
    } else {
      Presonus::UC::DataChannel channel(incoming, outgoing);
      exercise(channel);
    }
    require(outgoing.read(got.data(), 3) == 3 && got == out);
    require(outgoing.read(got.data(), 3) == 3 && got == in);
    require(incoming.write(in.data(), 3) == 3);
    require(incoming.read(got.data(), 3) == 3 && got == in);
  }
}
