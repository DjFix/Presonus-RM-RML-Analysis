#include "presonus/surface/MarkerPageComponent.hpp"
#include "presonus/surface/StartPageComponent.hpp"
#include <cstdlib>
#include <iostream>
#include <new>
#include <string>
static void *watched, *parameters[4];
static unsigned children, releases, parameterReleases, parameterCount;
void operator delete(void *p) noexcept {
  for (unsigned i = 0; i < parameterCount; ++i)
    if (p == parameters[i])
      ++parameterReleases;
  if (p == watched) {
    ++releases;
    std::cout << "release " << children << " " << parameterReleases << '\n';
  }
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override { ++::children; }
};
extern "C" void
startD0(void *) asm("_ZN8Presonus7Surface18StartPageComponentD0Ev");
extern "C" void
markerD0(void *) asm("_ZN8Presonus7Surface19MarkerPageComponentD0Ev");
int main(int argc, char **argv) {
  if (argc != 2)
    return 2;
  std::string cls = argv[1];
  for (unsigned n = 0; n < 4; ++n) {
    children = releases = parameterReleases = parameterCount = 0;
    Core::Portable::Component *subject =
        cls == "StartPageComponent"
            ? static_cast<Core::Portable::Component *>(
                  new Presonus::Surface::StartPageComponent)
            : static_cast<Core::Portable::Component *>(
                  new Presonus::Surface::MarkerPageComponent);
    for (unsigned j = 0; j < n; ++j) {
      subject->addChild(new Child);
      Core::Portable::ParamInfo info{};
      info.type = Core::Portable::ParamInfo::kFloat;
      info.tag = 2000 + j;
      info.minValue = 0;
      info.maxValue = 1;
      subject->addParameters(&info, 1);
      parameters[parameterCount++] = subject->getParameterByTag(info.tag);
      if (!parameters[j])
        return 3;
    }
    Child borrowed;
    subject->addChild(&borrowed);
    subject->removeChild(&borrowed);
    watched = subject;
    if (cls == "StartPageComponent")
      startD0(subject);
    else
      markerD0(subject);
    if (children != n || parameterReleases != n || releases != 1 ||
        borrowed.getParent() != nullptr)
      return 4;
    std::cout << n << " " << children << " " << parameterReleases << " "
              << releases << " borrowed-alive\n";
    watched = nullptr;
    parameterCount = 0;
  }
}
