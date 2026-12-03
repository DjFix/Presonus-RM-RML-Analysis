#include "presonus/mixer_update/FirmwareUpdateComponent.hpp"
#include <atomic>
#include <cassert>
#include <chrono>
#include <cstdlib>
#include <thread>
static void *parent, *worker;
static unsigned parentFrees, workerFrees, terminations;
static std::atomic<unsigned> worked{0}, taskDestroyed{0};
extern "C" void realTerminate(Core::Portable::BackgroundWorker *) asm(
    "__real__ZN4Core8Portable16BackgroundWorker9terminateEv");
extern "C" void wrapTerminate(Core::Portable::BackgroundWorker *) asm(
    "__wrap__ZN4Core8Portable16BackgroundWorker9terminateEv");
extern "C" void wrapTerminate(Core::Portable::BackgroundWorker *p) {
  assert(p == worker);
  ++terminations;
  realTerminate(p);
}
void operator delete(void *p) noexcept {
  if (p == worker) {
    assert(terminations == 1);
    ++workerFrees;
  }
  if (p == parent) {
    assert(workerFrees == 1);
    ++parentFrees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Task final : Core::Portable::BackgroundTask {
  void work() override { ++worked; }
  ~Task() override { ++taskDestroyed; }
};
extern "C" void d0(Presonus::Mixer::FirmwareUpdateComponent *) asm(
    "_ZN8Presonus5Mixer23FirmwareUpdateComponentD0Ev");
extern "C" void d1(Presonus::Mixer::FirmwareUpdateComponent *) asm(
    "_ZN8Presonus5Mixer23FirmwareUpdateComponentD1Ev");
extern "C" void d2(Presonus::Mixer::FirmwareUpdateComponent *) asm(
    "_ZN8Presonus5Mixer23FirmwareUpdateComponentD2Ev");
int main() {
  for (auto destroy : {d0, d1, d2})
    for (bool runTask : {false, true}) {
      auto *p = new Presonus::Mixer::FirmwareUpdateComponent(
          presonus::mixer_update::CallbackSourcePort{}, nullptr, 0, nullptr,
          nullptr);
      parent = p;
      worker = &p->sourcePortWorker();
      parentFrees = workerFrees = terminations = 0;
      worked = taskDestroyed = 0;
      if (runTask) {
        p->sourcePortWorker().addTask(new Task);
        const auto deadline =
            std::chrono::steady_clock::now() + std::chrono::seconds(3);
        while (taskDestroyed.load() == 0 &&
               std::chrono::steady_clock::now() < deadline)
          std::this_thread::yield();
        assert(worked == 1 && taskDestroyed == 1);
      }
      destroy(p);
      assert(terminations == 1 && workerFrees == 1 &&
             parentFrees == unsigned(destroy == d0));
      if (destroy != d0)
        ::operator delete(p);
      assert(parentFrees == 1);
      parent = worker = nullptr;
    }
}
