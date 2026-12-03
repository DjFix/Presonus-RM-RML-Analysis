#include "presonus/FileRequestCompletionHandler.hpp"

#include <iostream>
#include <type_traits>

namespace {

void *expectedReceiver = nullptr;
int receiverDeletes = 0;
int completeDestructors = 0;
int callbackCalls = 0;

struct NoOwnedStateHandler final : FileRequestCompletionHandler {
  void onLoadFileCompleted(Core::IO::MemoryStream *,
                           Core::CStringPtr) override {
    ++callbackCalls;
  }
};

struct VirtualLifecycleHandler final : FileRequestCompletionHandler {
  ~VirtualLifecycleHandler() override { ++completeDestructors; }

  void onLoadFileCompleted(Core::IO::MemoryStream *,
                           Core::CStringPtr) override {
    ++callbackCalls;
  }
};

static_assert(std::is_abstract_v<FileRequestCompletionHandler>);
static_assert(sizeof(NoOwnedStateHandler) ==
              sizeof(FileRequestCompletionHandler));
static_assert(alignof(NoOwnedStateHandler) ==
              alignof(FileRequestCompletionHandler));

} // namespace

extern "C" void exactDeletingDestructor(FileRequestCompletionHandler *) asm(
    "_ZN28FileRequestCompletionHandlerD0Ev");
extern "C" void realDelete(void *) asm("__real__ZdlPv");
extern "C" void wrapDelete(void *) asm("__wrap__ZdlPv");

extern "C" void wrapDelete(void *receiver) {
  const bool matched = receiver == expectedReceiver;
  realDelete(receiver);
  if (matched)
    ++receiverDeletes;
}

extern "C" void
fileRequestCompletionProviderAnchor(Core::Portable::FileIOCompletionHandler *);

int main() {
  {
    VirtualLifecycleHandler complete;
    fileRequestCompletionProviderAnchor(&complete);
    expectedReceiver = &complete;
  }
  if (receiverDeletes != 0 || completeDestructors != 1)
    return 1;

  auto *exactFixture = new NoOwnedStateHandler;
  FileRequestCompletionHandler *exactBase = exactFixture;
  if (static_cast<void *>(exactBase) != static_cast<void *>(exactFixture))
    return 2;

  // Exercise the exact Itanium D0 entry through its emitted ABI symbol, on an
  // empty test subclass with the same storage requirements and base address.
  expectedReceiver = exactFixture;
  exactDeletingDestructor(exactBase);
  const int directDeletes = receiverDeletes;
  if (directDeletes != 1 || completeDestructors != 1 || callbackCalls != 0)
    return 3;

  auto *virtualFixture = new VirtualLifecycleHandler;
  expectedReceiver = virtualFixture;
  Core::Portable::FileIOCompletionHandler *completion = virtualFixture;
  delete completion;
  if (receiverDeletes != 2 || completeDestructors != 2 || callbackCalls != 0)
    return 4;
  std::cout << directDeletes << ' ' << receiverDeletes - directDeletes << ' '
            << completeDestructors << ' ' << callbackCalls << '\n';
}
