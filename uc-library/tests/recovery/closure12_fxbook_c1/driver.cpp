#include "presonus/panel/FXBook.hpp"

#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>

namespace {
bool parse(const char *text, long long &value) {
  errno = 0;
  char *end = nullptr;
  value = std::strtoll(text, &end, 10);
  return errno == 0 && end != text && *end == '\0';
}
} // namespace

int main(int argc, char **argv) {
  if (argc != 4)
    return 2;
  long long value = 0, preset = 0, parameter = 0;
  if (!parse(argv[1], value) || !parse(argv[2], preset) ||
      !parse(argv[3], parameter) || value < std::numeric_limits<int>::min() ||
      value > std::numeric_limits<int>::max() || preset < 0 || parameter < 0 ||
      preset > 0xffffffffLL || parameter > 0xffffffffLL)
    return 2;

  // Canonical constructor; deliberately no replacement implementation.
  Presonus::Panel::FXBook book(
      static_cast<int>(value),
      reinterpret_cast<Presonus::Panel::FxPresetComponent *>(
          static_cast<std::uintptr_t>(preset)),
      reinterpret_cast<Core::Portable::Parameter *>(
          static_cast<std::uintptr_t>(parameter)));
  using presonus::panel::BookInspector;
  using presonus::panel::FXBookInspector;
  std::cout << "{\"initial_value\":" << BookInspector::initialValue(book)
            << ",\"preset\":"
            << reinterpret_cast<std::uintptr_t>(FXBookInspector::preset(book))
            << ",\"parameter\":"
            << reinterpret_cast<std::uintptr_t>(
                   FXBookInspector::parameter(book))
            << ",\"count\":" << BookInspector::count(book)
            << ",\"active_position\":" << BookInspector::zero90(book)
            << ",\"previous_position\":" << BookInspector::zero94(book)
            << ",\"internal_storage\":"
            << (BookInspector::storage(book) != nullptr)
            << ",\"owns_portable_storage\":" << BookInspector::ownsStorage(book)
            << "}\n";
  // Normal lifetime unwinds the actual canonical empty Book. The two stored
  // pointers are identities only and must never be dereferenced or deleted.
}
