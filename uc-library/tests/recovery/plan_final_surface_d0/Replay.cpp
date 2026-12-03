#include "presonus/MappingTable.hpp"
#include "presonus/surface/ScribbleStripController.hpp"
#include "presonus/surface/SurfaceChannelComponent.hpp"
#include "presonus/surface/SurfaceInputComponent.hpp"
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
static void *watched;
static unsigned children, releases, rootDestroyed;
void operator delete(void *p) noexcept {
  if (p == watched) {
    ++releases;
    std::cout << "release " << children << '\n';
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override { ++::children; }
};
struct Root : Core::Portable::ViewController {
  void *castTo(TypeID) override { return nullptr; }
  Core::Portable::View *createView(const char *) override { return nullptr; }
  void *getObjectForView(const char *, const char *) override {
    return nullptr;
  }
  ~Root() override { ++rootDestroyed; }
};
extern "C" void
channelD0(void *) asm("_ZN8Presonus7Surface23SurfaceChannelComponentD0Ev");
extern "C" void
inputD0(void *) asm("_ZN8Presonus7Surface21SurfaceInputComponentD0Ev");
extern "C" void
scribbleD0(void *) asm("_ZN8Presonus7Surface23ScribbleStripControllerD0Ev");
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  std::string cls = argv[1];
  for (unsigned n = 0; n < 4; ++n) {
    children = releases = 0;
    if (cls == "ScribbleStripController") {
      Presonus::MappingTable mapping;
      Root root;
      auto *subject =
          new Presonus::Surface::ScribbleStripController(n, mapping, root);
      watched = subject;
      scribbleD0(subject);
      if (rootDestroyed != n || releases != 1)
        return 3;
      std::cout << n << " " << children << " " << releases
                << " borrowed-alive\n";
    } else {
      Core::Portable::Component *subject =
          cls == "SurfaceChannelComponent"
              ? static_cast<Core::Portable::Component *>(
                    new Presonus::Surface::SurfaceChannelComponent)
              : static_cast<Core::Portable::Component *>(
                    new Presonus::Surface::SurfaceInputComponent);
      for (unsigned j = 0; j < n; ++j)
        subject->addChild(new Child);
      Child borrowed;
      subject->addChild(&borrowed);
      subject->removeChild(&borrowed);
      watched = subject;
      if (cls == "SurfaceChannelComponent")
        channelD0(subject);
      else
        inputD0(subject);
      if (children != n || releases != 1 || borrowed.getParent() != nullptr)
        return 4;
      std::cout << n << " " << children << " " << releases
                << " borrowed-alive\n";
    }
    watched = nullptr;
  }
}
