#ifdef NDEBUG
#error Assertions must remain enabled for lifetime replay
#endif
#include "presonus/ColorButton.hpp"
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <new>
using namespace Core;
using namespace Core::Portable;
struct Param final : NumericParam {
  explicit Param(const ParamInfo &info) : NumericParam(info) {}
  int observers() const { return observerList.count(); }
};
struct Image final : Bitmap {
  int uses() const { return useCount; }
};
static void *receiver;
static unsigned frees;
static Param *primary, *secondary;
static Image *leftImage, *rightImage;
void operator delete(void *p) noexcept {
  if (p == receiver) {
    assert(primary->observers() == 0 && secondary->observers() == 0);
    assert(leftImage->uses() == 0 && rightImage->uses() == 0);
    ++frees;
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
extern "C" void colorD0(ColorButton *) asm("_ZN11ColorButtonD0Ev");
extern "C" void colorD1(ColorButton *) asm("_ZN11ColorButtonD1Ev");
int main() {
  ParamInfo info{};
  unsigned cases = 0;
  for (int deleting = 0; deleting < 2; ++deleting)
    for (int observers = 0; observers < 3; ++observers)
      for (int resources = 0; resources < 5; ++resources) {
        Param p(info), q(info);
        Image a, b, borrowed;
        primary = &p;
        secondary = &q;
        leftImage = &a;
        rightImage = &b;
        Parameter *color = observers == 0 ? nullptr : observers == 1 ? &q : &p;
        auto *button = new ColorButton(Rect(0, 0, 8, 8), &p, color);
        assert(p.observers() == (observers == 2 ? 2 : 1));
        assert(q.observers() == (observers == 1 ? 1 : 0));
        Bitmap *image =
            resources == 1 || resources == 3 || resources == 4 ? &a : nullptr;
        Bitmap *icon = resources == 2 || resources == 3 ? &b
                       : resources == 4                 ? &a
                                                        : nullptr;
        button->setImage(BitmapReference(image));
        button->setIcon(BitmapReference(icon));
        button->bindDrawingSources(nullptr, &borrowed);
        assert(a.uses() == (image == &a) + (icon == &a));
        assert(b.uses() == (icon == &b));
        receiver = button;
        frees = 0;
        if (deleting)
          colorD0(button);
        else {
          colorD1(button);
          assert(frees == 0);
        }
        assert(p.observers() == 0 && q.observers() == 0);
        assert(a.uses() == 0 && b.uses() == 0 && borrowed.uses() == 0);
        assert(frees == unsigned(deleting));
        receiver = nullptr;
        if (!deleting)
          ::operator delete(button);
        ++cases;
      }
  std::printf("%u provider lifetime cases passed; exact D0/D1, actual receiver "
              "free, primary/secondary alias observers, null/distinct/aliased "
              "image/icon, borrowed fallback preserved\n",
              cases);
}
