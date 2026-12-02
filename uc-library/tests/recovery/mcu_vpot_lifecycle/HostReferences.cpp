#include "presonus/McuVpotControl.hpp"
#undef NDEBUG
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>

namespace {
void *watched = nullptr;
unsigned deallocations = 0;
} // namespace
void operator delete(void *p) noexcept {
  if (p == watched)
    ++deallocations;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }

struct BitmapProbe : Core::Portable::Bitmap {
  int references() const { return useCount; }
};
struct ControlProbe : Presonus::McuVpotControl {
  using Presonus::McuVpotControl::McuVpotControl;
  void attach(BitmapProbe &a, BitmapProbe &b, BitmapProbe &c) {
    image_ = &a;
    strip_ = &b;
    slice_ = &c;
  }
};

int main() {
  // Real CCL BitmapReferences release references; Bitmap itself is borrowed
  // here and is not deleted when the reference count reaches zero.
  BitmapProbe image, strip, slice;
  auto *control = new ControlProbe(Core::Rect(7, 9, 112, 30), nullptr);
  auto state = control->portableState();
  assert(state.image == nullptr && state.strip == nullptr &&
         state.slice == nullptr && state.value == 0 &&
         state.styleParameter == nullptr && state.dotParameter == nullptr);
  // Observe constructor output before any setters/draw or bitmap attachment.
  // Only image/style/dot nullness maps to established native app fields.
  // value and the extra portable references are source-port-only checks.
  std::printf("constructor image_present=%d style_present=%d dot_present=%d "
              "portable_value=%d extra_refs_present=%d,%d\n",
              int(state.image != nullptr), int(state.styleParameter != nullptr),
              int(state.dotParameter != nullptr), state.value,
              int(state.strip != nullptr), int(state.slice != nullptr));
  control->attach(image, strip, slice);
  assert(image.references() == 1 && strip.references() == 1 &&
         slice.references() == 1);
  watched = control;
  // Delete through the real pinned Slider base to exercise virtual deleting
  // dispatch. No deallocation event is appended by the test.
  Core::Portable::Slider *base = control;
  delete base;
  assert(deallocations == 1);
  assert(image.references() == 0 && strip.references() == 0 &&
         slice.references() == 0);
  std::printf(
      "actual_host_delete_calls=%u image_refs=%d strip_refs=%d slice_refs=%d\n",
      deallocations, image.references(), strip.references(),
      slice.references());
}
