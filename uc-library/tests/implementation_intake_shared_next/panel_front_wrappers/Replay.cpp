#include "presonus/panel/Fat24FrontPanelComponent.hpp"
#include "presonus/panel/RogueFrontPanelComponent.hpp"
#include <cassert>
#include <cstdlib>
#include <iostream>
#include <string>
using namespace Presonus::Panel;
int children = 0, frees = 0;
void *watched = nullptr;
void operator delete(void *p) noexcept {
  if (p == watched)
    ++frees;
  std::free(p);
}
void operator delete(void *p, std::size_t) noexcept { ::operator delete(p); }
struct Child : Core::Portable::Component {
  ~Child() override { ++::children; }
};
template <class T> void exercise(int count) {
  void *p = ::operator new(sizeof(T));
  watched = p;
  children = frees = 0;
  auto *object = new (p) T(typename T::SourcePortConstruction{});
  for (int i = 0; i < count; ++i)
    object->portableState().component.addChild(new Child);
  object->~T();
  assert(children == count && frees == 0);
  watched = nullptr;
  ::operator delete(p);
  std::cout << children << " 0\n";
}
int main(int argc, char **argv) {
  assert(argc == 3);
  int n = std::stoi(argv[2]);
  std::string mode = argv[1];
  if (mode == "base")
    exercise<FrontPanelComponent>(n);
  else if (mode == "fat")
    exercise<Fat24FrontPanelComponent>(n);
  else
    exercise<RogueFrontPanelComponent>(n);
}
