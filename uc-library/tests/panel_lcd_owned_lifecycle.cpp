#include "presonus/panel/LCDComponent.hpp"
#include "presonus/panel/TextEntryElement.hpp"
#include "presonus/panel/control.hpp"
#include <cassert>
#include <cstdio>
#include <cstring>
#include <new>
using namespace Presonus::Panel;
extern "C" void __real__ZdlPv(void *);
extern "C" void __real__ZdlPvm(void *, unsigned long);
static void *tracked[16]{};
static void *freed[16]{};
static int freeCount = 0;
static int bookOrder[16]{};
static int bookCount = 0;
static int pageCount = 0;
static LCDComponent *owner;
static std::atomic<int> reentrantUpdates{0};
static std::atomic<int> reentrantControlCalls{0};
struct ReentrantControl : Control {
  ReentrantControl() : Control(77) {}
  bool setParameter(Core::Portable::Parameter *p, int mode) override {
    assert(owner->getBook());
    owner->setEditEncoder(this);
    ++reentrantControlCalls;
    return Control::setParameter(p, mode);
  }
};
static void observedFree(void *p) {
  for (auto *q : tracked)
    if (p && p == q)
      freed[freeCount++] = p;
}
extern "C" void __wrap__ZdlPv(void *p) {
  observedFree(p);
  __real__ZdlPv(p);
}
extern "C" void __wrap__ZdlPvm(void *p, unsigned long n) {
  observedFree(p);
  __real__ZdlPvm(p, n);
}
struct TrackedBook : Book {
  explicit TrackedBook(int n) : Book(n), n(n) {}
  ~TrackedBook() override {
    assert(owner->sourcePortStopped());
    bookOrder[bookCount++] = n;
  }
  void update(IDisplay &display) override {
    assert(owner->getBook() == this);
    owner->bindCurrentBook(this);
    ++reentrantUpdates;
    Book::update(display);
  }
  int n;
};
struct TrackedPage : Page {
  TrackedPage(const char *n, const ElementInfo *i, int c) : Page(n, i, c) {}
  ~TrackedPage() override {
    assert(owner->sourcePortStopped());
    ++pageCount;
  }
};
struct TestLCD : LCDComponent {
  using LCDComponent::LCDComponent;
  inline static int virtualEntryCalls = 0;
  inline static int virtualIdleCalls = 0;
  int threadEntry() override {
    ++virtualEntryCalls;
    return 73;
  }
  void doIdle() override { ++virtualIdleCalls; }
  Book *createBook(int n) const override { return new TrackedBook(n); }
  Page *createPage(const char *n, const ElementInfo *i, int c) const override {
    return new TrackedPage(n, i, c);
  }
};
extern "C" void
originalD1(LCDComponent *) asm("_ZN8Presonus5Panel12LCDComponentD1Ev");
extern "C" void
originalD2(LCDComponent *) asm("_ZN8Presonus5Panel12LCDComponentD2Ev");
struct IdleChild : Core::Portable::Component {
  int calls = 0;
  void onIdle() override { ++calls; }
};
struct IdleLCD : LCDComponent {
  int calls = 0;
  void onIdle() override {
    ++calls;
    LCDComponent::onIdle();
  }
};
static void priorMethodBehavior() {
  Book first(1), second(2), duplicate(1), minusOne(-1);
  Book *roster[]{nullptr, &first, &second, &duplicate, &minusOne};
  IdleLCD lcd;
  // Synchronous accepted accessor/idle domain, separate from actual worker
  // tests.
  lcd.release();
  assert(lcd.getBook() == nullptr && lcd.editEncoder() == nullptr);
  lcd.bindBooks(LCDComponent::Books(roster, 5));
  lcd.bindCurrentBook(&duplicate);
  assert(lcd.getBook() == &duplicate);
  assert(lcd.getBook(1) == &first && lcd.getBook(2) == &second);
  assert(lcd.getBook(-1) == &minusOne && !lcd.getBook(33));
  lcd.bindBooks(LCDComponent::Books(roster, 0));
  assert(!lcd.getBook(1) && lcd.getBook() == &duplicate);
  auto firstNew = std::unique_ptr<Book>(lcd.createBook(17));
  auto secondNew = std::unique_ptr<Book>(lcd.createBook(17));
  assert(firstNew && secondNew && firstNew != secondNew);
  assert(firstNew->getTag() == 17 && !firstNew->getActivePage());
  auto *child = new IdleChild;
  lcd.addChild(child);
  lcd.onIdle();
  assert(lcd.calls == 1 && child->calls == 1);
  LCDComponent &base = lcd;
  base.doIdle();
  assert(lcd.calls == 2 && child->calls == 2);
}
static void exercise(LCDComponent &lcd) {
  owner = &lcd;
  assert(lcd.getParameterByTag(10001));
  assert(std::strcmp(lcd.getParameterByTag(10001)->getName(),
                     "textentryencoder") == 0);
  assert(lcd.getParameterByTag(10001)->getValue() == .5f);
  ElementInfo info{};
  info.observation[0] =
      255; // Real Page factory: unsupported Element, retained empty Page.
  PageInfo pages[]{{&info, "test", 1}, {nullptr, nullptr, 0}};
  auto *first = lcd.addBook(pages, 1);
  auto *second = lcd.addBook(nullptr, 2);
  tracked[0] = first;
  tracked[1] = second;
  tracked[2] = first->getActivePage();
  assert(lcd.getBook(1) == first && lcd.getBook(2) == second);
  const int updateBaseline = reentrantUpdates.load();
  const int controlBaseline = reentrantControlCalls.load();
  static ReentrantControl encoder; // outlives every release/in-flight callback
  lcd.setEditEncoder(&encoder);
  lcd.bindCurrentBook(first);
  // Every exercise needs new callbacks after this binding. An earlier empty
  // worker cycle or callbacks from another LCD cannot satisfy this regression.
  for (int i = 0; i < 100 && (reentrantUpdates.load() <= updateBaseline ||
                              reentrantControlCalls.load() <= controlBaseline);
       ++i)
    Core::Threads::CurrentThread::sleep(5);
  assert(reentrantUpdates.load() > updateBaseline);
  assert(reentrantControlCalls.load() > controlBaseline);
  lcd.bindCurrentBook(nullptr);
}
static void checkReset() {
  presonus::panel::portable::TextEntryState state;
  TextEntryElement inspector(state);
  assert(inspector.getParam() == nullptr);
}
static void check() {
  assert(bookCount == 2 && bookOrder[0] == 1 && bookOrder[1] == 2);
  assert(pageCount == 1);
  checkReset();
  assert(freeCount >= 3);
  assert(freed[0] == tracked[2]); // actual Page delete before first Book delete
  assert(freed[1] == tracked[0] && freed[2] == tracked[1]);
}
static void reset() {
  for (auto &p : tracked)
    p = nullptr;
  for (auto &p : freed)
    p = nullptr;
  freeCount = bookCount = pageCount = 0;
}
int main(int argc, char **argv) {
  if (argc == 2 && std::strcmp(argv[1], "--binding-regression") == 0) {
    for (int iteration = 0; iteration < 2; ++iteration) {
      {
        TestLCD lcd;
        exercise(lcd);
      }
      check();
      reset();
    }
    std::puts(
        "each binding observed fresh reentrant Control and Book callbacks");
    return 0;
  }
  priorMethodBehavior();
  {
    TestLCD lcd;
    exercise(lcd);
    lcd.release();
    assert(lcd.sourcePortStopped());
    lcd.release(); // real release is idempotent
  }
  assert(TestLCD::virtualEntryCalls == 0);
  check();
  reset();
  {
    auto *lcd = new TestLCD;
    exercise(*lcd);
    tracked[3] = lcd;
    delete lcd; // actual deleting destructor and actual allocator
    check();
    assert(freed[3] == tracked[3]);
  }
  reset();
  { // Actual LCDComponent D0, independent of derived TestLCD deleting target.
    auto *lcd = new LCDComponent;
    auto *book = lcd->addBook(nullptr, 9);
    tracked[0] = book;
    tracked[1] = lcd;
    delete lcd;
    assert(freeCount == 2 && freed[0] == book && freed[1] == lcd);
    checkReset();
    reset();
  }
  {
    TestLCD lcd;
    LCDComponent &base = lcd;
    assert(base.threadEntry() == 73);
    base.doIdle();
    assert(TestLCD::virtualEntryCalls == 1 && TestLCD::virtualIdleCalls == 1);
    lcd.release();
  }
  // Explicit emitted base D1/D2 variants on separately constructed storage.
  alignas(LCDComponent) unsigned char storage[sizeof(LCDComponent)];
  for (auto destroy : {originalD1, originalD2}) {
    auto *lcd = new (storage) LCDComponent;
    auto *book = lcd->addBook(nullptr, 9);
    tracked[0] = book;
    destroy(lcd);
    assert(freeCount == 1 && freed[0] == book);
    reset();
  }
  {
    Book borrowed(17);
    Book *items[]{&borrowed};
    LCDComponent lcd;
    lcd.bindBooks(LCDComponent::Books(items, 1));
    assert(lcd.getBook(17) == &borrowed);
    lcd.release();
  } // ASAN-independent concrete borrowed stack lifetime remains valid
  {
    auto first = std::make_unique<LCDComponent>();
    auto second = std::make_unique<LCDComponent>();
    presonus::panel::portable::TextEntryState state;
    TextEntryElement inspector(state);
    assert(inspector.getParam() == second->getParameterByTag(10001));
    first.reset();
    assert(inspector.getParam() ==
           nullptr); // native role-wide reset, no invented stack
    assert(second->getParameterByTag(10001));
    second.reset();
  }
  std::puts("real CCL started worker completed before actual owned Book/Page "
            "destruction; D0/D1/D2 and borrowed roster pass");
}
