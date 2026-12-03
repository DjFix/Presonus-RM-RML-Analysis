#include "presonus/panel/SceneBook.hpp"
#include <cassert>
#include <iostream>
int main(int argc, char **argv) {
  assert(argc == 2);
  int value = std::stoi(argv[1]);
  Presonus::Panel::Book base(value);
  Presonus::Panel::SceneBook object(value);
  assert(base.getTag() == object.bookState().getTag());
  assert(object.opaqueDispatchIdentity() == 0x32a268);
  std::cout << object.bookState().getTag() << " 3318376\n";
}
