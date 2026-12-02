#pragma once
#include "core/portable/corecomponent.h"
#include "core/system/corethread.h"
#include "presonus/panel/Book.hpp"
#include <atomic>
#include <memory>
namespace Presonus::Panel {
class Control;
// Intentional portable descriptor from native three-word accesses. Original
// field declarations, ARM layout and ABI are unresolved.
struct PageInfo {
  const ElementInfo *elements;
  const char *name;
  int count;
};
// Source-port lifecycle. Storage, synchronization and cooperative join adapt
// the observed original cancellation sequence; no original ARM layout claim.
class LCDComponent : public Core::Portable::Component {
public:
  LCDComponent();
  // Independent named convenience constructor, not the original no-arg
  // interface.
  explicit LCDComponent(const char *name);
  ~LCDComponent() override;
  using Books = Core::ConstVector<Book *>;
  // Borrowed storage/books/current book/encoder must outlive release().
  void bindBooks(const Books &books) noexcept;
  void bindCurrentBook(Book *book) noexcept;
  void setEditEncoder(Control *encoder);
  Control *editEncoder() const noexcept;
  Book *getBook() const;
  Book *getBook(int tag) const;
  void onIdle() override;
  virtual void doIdle();
  virtual Book *createBook(int tag) const;
  virtual Page *createPage(const char *name, const ElementInfo *infos,
                           int count) const;
  Book *addBook(const PageInfo *infos, int tag);
  void release();
  virtual int threadEntry();
  // Independent observation API for this source port, not recovered methods.
  bool sourcePortStopped() const noexcept;
  unsigned sourcePortCycles() const noexcept { return cycles_.load(); }

private:
  struct Worker;
  std::unique_ptr<Worker> worker_;
  Core::Vector<Book *> ownedBooks_;
  Books books_{nullptr, 0};
  bool borrowedRoster_ = false;
  Book *currentBook_ = nullptr;
  Control *editEncoder_ = nullptr;
  mutable Core::Threads::Lock stateLock_;
  std::atomic<bool> stop_{false};
  std::atomic<unsigned> cycles_{0};
};
} // namespace Presonus::Panel
