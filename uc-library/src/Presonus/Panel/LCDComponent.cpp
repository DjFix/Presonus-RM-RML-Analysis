#include "presonus/panel/LCDComponent.hpp"
#include "core/system/corethread.h"
#include "presonus/panel/TextEntryElement.hpp"
#include "presonus/panel/control.hpp"
#include "presonus/surface_panel/BitmapDrawing.hpp"
#include <cstring>
#include <stdexcept>
namespace Presonus::Panel {
struct LCDComponent::Worker : Core::Threads::Thread {
  explicit Worker(LCDComponent &owner) : owner(owner) {}
  int threadEntry() override {
    struct Completion {
      std::atomic<bool> &done;
      ~Completion() { done.store(true); }
    } completion{completed};
    // Qualified base dispatch avoids a virtual call while the owning base
    // constructor starts the worker before a derived constructor finishes.
    // Derived worker-entry overrides are not dispatched by this source port.
    return owner.LCDComponent::threadEntry();
  }
  LCDComponent &owner;
  std::atomic<bool> completed{false};
  bool joined = false;
};
LCDComponent::LCDComponent() : LCDComponent("") {}
LCDComponent::LCDComponent(const char *name) : Component(name) {
  Core::Portable::ParamInfo info{};
  info.type = Core::Portable::ParamInfo::kFloat;
  info.tag = 10001;
  std::memcpy(info.name, "textentryencoder", 17);
  info.minValue = 0.f;
  info.maxValue = 1.f;
  info.defaultValue = .5f;
  info.deltaValue = .1f;
  auto parameter = std::make_unique<Core::Portable::NumericParam>(info, true);
  const int previousCount = paramList.count();
  paramList.add(parameter.get());
  if (paramList.count() != previousCount + 1 ||
      paramList.at(previousCount) != parameter.get())
    throw std::bad_alloc();
  TextEntryElement::setEncoderParam(parameter.release());
  try {
    // Real app singleton/provider; initialize before a second thread accesses
    // it.
    (void)BitmapDisplay::instance();
    worker_ = std::make_unique<Worker>(*this);
    worker_->start();
    if (!worker_->getID())
      throw std::runtime_error("LCD worker did not start");
  } catch (...) {
    TextEntryElement::setEncoderParam(nullptr);
    throw;
  }
}
LCDComponent::~LCDComponent() {
  release();
  for (int i = 0; i < ownedBooks_.count(); ++i)
    delete ownedBooks_.at(i);
  TextEntryElement::setEncoderParam(nullptr);
  // Vector buffer, joined real Thread and real Component/ParamList follow.
}
void LCDComponent::release() {
  if (!worker_ || worker_->joined)
    return;
  stop_.store(true);
  Core::Threads::CurrentThread::sleep(100);
  // Intentional source-port adaptation: cooperative exit and actual join
  // replace native terminate/release/terminate. Never delete Books while entry
  // is live.
  worker_->join(0);
  if (!worker_->completed.load())
    std::terminate();
  worker_->joined = true;
  Core::Threads::ScopedLock guard(stateLock_);
  editEncoder_ = nullptr;
}
bool LCDComponent::sourcePortStopped() const noexcept {
  return worker_ && worker_->joined && worker_->completed.load();
}
int LCDComponent::threadEntry() {
  auto &display = BitmapDisplay::instance();
  while (!stop_.load()) {
    Core::Threads::CurrentThread::sleep(40);
    if (stop_.load())
      break;
    Book *book;
    Control *encoder;
    {
      Core::Threads::ScopedLock guard(stateLock_);
      book = currentBook_;
      encoder = editEncoder_;
    }
    // Never hold the nonrecursive state lock across application virtual calls.
    // Borrowed objects remain live through release(); owned Books until join.
    if (book) {
      if (encoder)
        encoder->setParameter(book->getActiveParam(), 0);
      book->update(display);
    } else
      display.update(false);
    ++cycles_;
  }
  return 0;
}
void LCDComponent::bindBooks(const Books &books) noexcept {
  Core::Threads::ScopedLock guard(stateLock_);
  books_ = books;
  borrowedRoster_ = true;
}
void LCDComponent::bindCurrentBook(Book *book) noexcept {
  Core::Threads::ScopedLock guard(stateLock_);
  currentBook_ = book;
}
void LCDComponent::setEditEncoder(Control *encoder) {
  Core::Threads::ScopedLock guard(stateLock_);
  editEncoder_ = encoder;
}
Control *LCDComponent::editEncoder() const noexcept {
  Core::Threads::ScopedLock guard(stateLock_);
  return editEncoder_;
}
Book *LCDComponent::getBook() const {
  Core::Threads::ScopedLock guard(stateLock_);
  return currentBook_;
}
Book *LCDComponent::getBook(int tag) const {
  Core::Threads::ScopedLock guard(stateLock_);
  const auto find = [tag](const auto &roster) -> Book * {
    for (int i = 0; i < roster.count(); ++i) {
      auto *book = roster.at(i);
      if (book && book->getTag() == static_cast<unsigned>(tag))
        return book;
    }
    return nullptr;
  };
  return borrowedRoster_ ? find(books_) : find(ownedBooks_);
}
void LCDComponent::onIdle() { Component::onIdle(); }
void LCDComponent::doIdle() { onIdle(); }
Book *LCDComponent::createBook(int tag) const { return new Book(tag); }
Page *LCDComponent::createPage(const char *name, const ElementInfo *infos,
                               int count) const {
  return new Page(name, infos, count);
}
Book *LCDComponent::addBook(const PageInfo *infos, int tag) {
  auto book = std::unique_ptr<Book>(createBook(tag));
  for (; infos && infos->count; ++infos) {
    auto page = std::unique_ptr<Page>(
        createPage(infos->name, infos->elements, infos->count));
    // Bounded source port: reject overflow rather than lose an unretained Page.
    if (!book->addOwnedPage(page))
      throw std::length_error("LCD Book page capacity exceeded");
  }
  Core::Threads::ScopedLock guard(stateLock_);
  auto *result = book.get();
  if (ownedBooks_.add(result))
    book.release();
  else
    return book.release(); // Native unretained Book remains caller-owned.
  return result;
}
} // namespace Presonus::Panel
