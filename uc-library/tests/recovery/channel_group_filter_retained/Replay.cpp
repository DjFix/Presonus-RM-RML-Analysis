#include "presonus/ChannelGroupFilter.hpp"

#include <algorithm>
#include <array>
#include <cstdlib>
#include <iostream>
#include <new>
#include <stdexcept>
#include <string_view>

using Presonus::ChannelGroupFilter;
extern "C" void constructBase(void *,
                              int) asm("_ZN8Presonus18ChannelGroupFilterC2Ei");

namespace {
enum class Fault { None, Refuse, Throw };
Fault fault = Fault::None;
bool watch = false;
unsigned char *allocation = nullptr;
std::size_t allocationSize = 0;
int attempts = 0;
constexpr unsigned char guard = 0x5a;

bool allocationCanaries() {
  return !allocation ||
         (allocation[-1] == guard && allocation[allocationSize] == guard);
}

void printVector(const Core::Vector<bool> &view) {
  std::cout << view.count() << ' ' << view.getCapacity() << ' '
            << (view.getItems() != nullptr);
  for (int index = 0; index < view.getCapacity(); ++index)
    std::cout << ' ' << view.getItems()[index];
}
} // namespace

void *operator new[](std::size_t size) {
  if (!watch)
    return ::operator new(size);
  ++attempts;
  if (fault == Fault::Refuse)
    return nullptr;
  if (fault == Fault::Throw)
    throw std::bad_alloc{};
  if (allocation)
    std::abort();
  auto *raw = static_cast<unsigned char *>(::operator new(size + 2));
  raw[0] = raw[size + 1] = guard;
  allocation = raw + 1;
  allocationSize = size;
  std::fill_n(allocation, size, 1);
  return allocation;
}

void operator delete[](void *ptr) noexcept {
  if (ptr && ptr == allocation) {
    if (!allocationCanaries())
      std::abort();
    --allocation;
    ptr = allocation;
    allocation = nullptr;
  }
  ::operator delete(ptr);
}

void operator delete[](void *ptr, std::size_t) noexcept {
  ::operator delete[](ptr);
}

namespace {
struct Storage {
  std::array<unsigned char, alignof(ChannelGroupFilter)> before;
  alignas(ChannelGroupFilter) unsigned char object[sizeof(ChannelGroupFilter)];
  std::array<unsigned char, alignof(ChannelGroupFilter)> after;

  Storage() {
    before.fill(guard);
    after.fill(guard);
  }

  bool intact() const {
    const auto expected = [](unsigned char value) { return value == guard; };
    return std::all_of(before.begin(), before.end(), expected) &&
           std::all_of(after.begin(), after.end(), expected);
  }
};

int providerResize(int requested, bool refuse) {
  Core::Vector<bool> vector(0, 5);
  fault = refuse ? Fault::Refuse : Fault::None;
  watch = true;
  const bool result = vector.resize(requested);
  watch = false;
  std::cout << result << ' ' << attempts << ' ';
  printVector(vector);
  std::cout << '\n';
  return allocationCanaries() ? 0 : 1;
}

void replayConstructor(std::string_view mode, int count, bool fail) {
  Storage storage;
  attempts = 0;
  fault = fail ? Fault::Throw : Fault::None;
  watch = true;
  try {
    ChannelGroupFilter *filter;
    if (mode == "base") {
      constructBase(storage.object, count);
      filter =
          std::launder(reinterpret_cast<ChannelGroupFilter *>(storage.object));
    } else {
      filter = new (storage.object) ChannelGroupFilter(count);
    }
    watch = false;
    std::cout << "ok " << attempts << ' ';
    printVector(filter->sourcePortVisibility());
    std::cout << ' ' << (storage.intact() && allocationCanaries()) << '\n';
    filter->~ChannelGroupFilter();
  } catch (const std::bad_alloc &) {
    watch = false;
    std::cout << "bad_alloc " << attempts << ' ' << storage.intact() << '\n';
  } catch (const std::length_error &) {
    watch = false;
    std::cout << "length_error " << attempts << ' ' << storage.intact() << '\n';
  }
}

void replaySetVisible(int count, int index, bool value, bool error) {
  Storage storage;
  watch = true;
  auto &filter = *new (storage.object) ChannelGroupFilter(count);
  watch = false;
  ChannelGroupFilter peer(0);
  for (int i = 0; i < count; ++i)
    filter.setVisible(i, i % 2 != 0);
  Core::ConstVector<bool>::getError() = error;
  filter.setVisible(index, value);
  printVector(filter.sourcePortVisibility());
  std::cout << ' ' << Core::ConstVector<bool>::getError() << ' '
            << filter.visible(index) << ' ' << peer.visible(-1) << ' '
            << (storage.intact() && allocationCanaries()) << '\n';
  filter.~ChannelGroupFilter();
}
} // namespace

int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  const std::string_view mode(argv[1]);
  int count = 0;
  bool fail = false;
  if (mode == "provider") {
    if (!(std::cin >> count >> fail))
      return 2;
    return providerResize(count, fail);
  }
  if (mode == "setvisible") {
    int index = 0;
    bool value = false, error = false;
    while (std::cin >> count >> index >> value >> error)
      replaySetVisible(count, index, value, error);
  } else if (mode == "complete" || mode == "base") {
    while (std::cin >> count >> fail)
      replayConstructor(mode, count, fail);
  } else {
    return 2;
  }
  return std::cin.eof() ? 0 : 2;
}
