#include "presonus/FocusRestorer.hpp"
#include <cassert>
#include <cstring>
#include <iostream>

int main() {
  using Presonus::FocusRestorer;
  using namespace Core::Portable;

  FocusRestorer::FocusInfo info;
  View first(Core::Rect(0, 0, 10, 20));
  View second(Core::Rect(0, 0, 10, 20));
  first.setName("first");
  second.setName("second");
  first.wantsFocus(true);
  second.wantsFocus(true);
  info.setView(first);

  const auto initialState = info.observedState;
  char initialName[32];
  std::memcpy(initialName, info.name.str(), sizeof(initialName));
  FocusRestorer::FindFilter mutableArgument(info);
  const auto &constInfo = info;
  FocusRestorer::FindFilter constArgument(constInfo);
  assert(info.observedState == initialState);
  assert(std::memcmp(initialName, info.name.str(), sizeof(initialName)) == 0);

  const ViewFilter &mutableFilter = mutableArgument;
  const ViewFilter &constFilter = constArgument;
  for (const auto *filter : {&mutableFilter, &constFilter}) {
    assert(filter->matches(&first));
    assert(!filter->matches(&second));
  }
  info.setView(second);
  for (const auto *filter : {&mutableFilter, &constFilter}) {
    assert(!filter->matches(&first));
    assert(filter->matches(&second));
  }
  std::cout << "2 constructor overloads across 2 live views and 2 snapshots\n";
}
