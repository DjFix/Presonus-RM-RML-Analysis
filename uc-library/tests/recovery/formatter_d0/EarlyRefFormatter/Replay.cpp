#include "presonus/mixer/EarlyRefFormatter.hpp"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <dlfcn.h>
#include <new>

using TestFormatter = Presonus::Mixer::EarlyRefFormatter;
static void *watched;
static unsigned sized, unsized, frees;
static std::size_t deleteSize;

extern "C" void __libc_free(void *) noexcept;
extern "C" void __real__ZdlPv(void *) noexcept;
extern "C" void __real__ZdlPvm(void *, std::size_t) noexcept;

extern "C" void free(void *pointer) noexcept {
  const bool matches = watched && pointer == watched;
  __libc_free(pointer);
  if (matches)
    ++frees;
}

extern "C" void __wrap__ZdlPv(void *pointer) noexcept {
  if (watched && pointer == watched)
    ++unsized;
  __real__ZdlPv(pointer);
}

extern "C" void __wrap__ZdlPvm(void *pointer, std::size_t size) noexcept {
  if (watched && pointer == watched) {
    ++sized;
    deleteSize = size;
  }
  __real__ZdlPvm(pointer, size);
}

[[gnu::noinline]] static void remove(Core::Formatter *formatter) {
  delete formatter;
}

int main() {
  auto *client = new TestFormatter;
  auto *server = new TestFormatter;
  auto *control = new TestFormatter;
  if (client == server || client == control || server == control)
    return 1;

  watched = control;
  control->TestFormatter::~TestFormatter();
  if (sized || unsized || frees)
    return 2;
  std::printf("control %p %u %u %u\n", watched, sized, unsized, frees);
  watched = nullptr;
  ::operator delete(control);

  const char *roles[] = {"client", "server"};
  TestFormatter *objects[] = {client, server};
  for (int i = 0; i < 2; ++i) {
    sized = unsized = frees = 0;
    deleteSize = 0;
    watched = objects[i];
    auto address = reinterpret_cast<std::uintptr_t>(watched);
    remove(objects[i]);
    if (sized + unsized != 1 || frees != 1 ||
        (sized && deleteSize != sizeof(TestFormatter)))
      return 3;
    watched = nullptr;
    std::printf("%s 0x%jx %u %u %u %zu %zu\n", roles[i],
                static_cast<std::uintmax_t>(address), sized, unsized, frees,
                deleteSize, sizeof(TestFormatter));
  }
  Dl_info sizedInfo{}, unsizedInfo{}, freeInfo{};
  if (!dladdr(reinterpret_cast<void *>(&__real__ZdlPvm), &sizedInfo) ||
      !dladdr(reinterpret_cast<void *>(&__real__ZdlPv), &unsizedInfo) ||
      !dladdr(reinterpret_cast<void *>(&__libc_free), &freeInfo))
    return 4;
  std::printf("providers\t%s\t%s\t%s\n", sizedInfo.dli_fname,
              unsizedInfo.dli_fname, freeInfo.dli_fname);
}
