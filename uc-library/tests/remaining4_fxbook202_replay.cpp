#ifdef NDEBUG
#error "Canonical replay requires active assertions"
#endif
#include "presonus/panel/FXBook.hpp"
#include <array>
#include <cassert>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <vector>
using namespace Presonus::Panel;
namespace {
std::array<void *, 33> tracked{};
std::array<void *, 33> childTracked{};
void *bookStorage = nullptr;
std::array<int, 256> events{};
int eventCount = 0;
void event(int code) {
  assert(eventCount < 256);
  events[eventCount++] = code;
}
struct Child : Element {
  int id;
  explicit Child(int n) : id(n) {}
  ~Child() override { event(1000 + id); }
  static void operator delete(void *p) noexcept { ::operator delete(p); }
};
struct OwnedPage : Page {
  int id;
  explicit OwnedPage(int n) : id(n) {
    auto *child = new Child(n);
    childTracked[n] = child;
    add(child);
  }
  ~OwnedPage() override { event(2000 + id); }
  static void operator delete(void *p) noexcept { ::operator delete(p); }
};
} // namespace
void operator delete(void *p) noexcept {
  if (p && p == bookStorage)
    event(-1);
  for (int i = 0; i < 33; ++i)
    if (p && p == tracked[i])
      event(i);
  for (int i = 0; i < 33; ++i)
    if (p && p == childTracked[i])
      event(3000 + i);
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void fxD0(FXBook *) asm("_ZN8Presonus5Panel6FXBookD0Ev");
extern "C" void fxD1(FXBook *) asm("_ZN8Presonus5Panel6FXBookD1Ev");
int main(int argc, char **argv) {
  assert(argc == 2);
  std::ifstream input(argv[1]);
  assert(input);
  int variant, count, cases = 0;
  std::string mask, encoded;
  while (input >> variant >> mask >> count >> encoded) {
    tracked.fill(nullptr);
    childTracked.fill(nullptr);
    bookStorage = nullptr;
    eventCount = 0;
    if (mask == "-")
      mask.clear();
    void *storage = ::operator new(sizeof(FXBook));
    auto *book = new (storage) FXBook(17, nullptr, nullptr);
    bookStorage = storage;
    for (unsigned i = 0; i < mask.size(); ++i) {
      auto *page = mask[i] == '1' ? new OwnedPage(i) : nullptr;
      tracked[i] = page;
      book->add(page);
    }
    OwnedPage *rejected = nullptr;
    if (mask.size() == 32) {
      rejected = new OwnedPage(32);
      book->add(rejected);
    }
    assert(presonus::panel::BookInspector::count(*book) == count);
    if (variant == 0)
      fxD0(book);
    else
      fxD1(book);
    // End the observed destruction interval before comparison allocations can
    // reuse the released addresses.
    tracked.fill(nullptr);
    childTracked.fill(nullptr);
    bookStorage = nullptr;
    std::vector<int> actual;
    int cursor = 0;
    for (unsigned i = 0; i < mask.size(); ++i)
      if (mask[i] == '1') {
        assert(events[cursor++] == 2000 + static_cast<int>(i));
        assert(events[cursor++] == 1000 + static_cast<int>(i));
        assert(events[cursor++] == 3000 + static_cast<int>(i));
        assert(events[cursor++] == static_cast<int>(i));
        actual.push_back(i);
      }
    if (variant == 0) {
      assert(events[cursor++] == -1);
      actual.push_back(-1);
    }
    assert(eventCount == cursor);
    std::vector<int> expected;
    if (encoded != "-") {
      std::istringstream s(encoded);
      std::string part;
      while (std::getline(s, part, ','))
        expected.push_back(std::stoi(part));
    }
    assert(actual == expected);
    tracked.fill(nullptr);
    childTracked.fill(nullptr);
    bookStorage = nullptr;
    if (variant == 1)
      ::operator delete(storage);
    if (rejected)
      delete rejected;
    ++cases;
  }
  // Failed convenience/inspection insertion retains ownership; borrowed copies
  // work.
  {
    Book full(0);
    for (int i = 0; i < 32; ++i)
      full.add(nullptr);
    std::unique_ptr<Page> page = std::make_unique<Page>();
    auto *saved = page.get();
    assert(!full.addOwnedPage(page) && page.get() == saved);
    presonus::panel::BorrowedBookState state(nullptr, 0);
    Book inspection(state);
    assert(!inspection.addOwnedPage(page) && page.get() == saved);
    inspection.add(saved);
    assert(presonus::panel::BookInspector::count(inspection) == 0);
    Page borrowed;
    Book first(0);
    first.addBorrowedPage(&borrowed);
    Book copy(first);
    Book owned(0);
    owned.add(new Page);
    bool rejected = false;
    try {
      Book forbidden(owned);
    } catch (const std::logic_error &) {
      rejected = true;
    }
    assert(rejected);
  }
  assert(cases == 14);
  std::cout << "portable raw add lifecycle cases " << cases
            << " and ownership boundaries\n";
}
