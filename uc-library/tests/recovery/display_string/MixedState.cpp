#include "core/portable/gui/corebitmap.h"
#include "presonus/DisplayCommandList.hpp"
#include <cassert>
#include <cstring>
#include <iostream>
using List = Presonus::DisplayCommandList;
struct StateMember {
  using Type = std::shared_ptr<List::State> List::*;
  friend Type observe(StateMember);
};
template <StateMember::Type member> struct ObserveState {
  friend StateMember::Type observe(StateMember) { return member; }
};
template struct ObserveState<&List::ownedState_>;
int main() {
  Core::Portable::Bitmap bitmap;
  Core::Portable::BitmapFont font("test", nullptr, false);
  font.setFontNumber(9);
  Core::Color color(1, 2, 3, 4);
  int cases = 0;
  for (int initialCount : {0, 47, 48, 49, 50})
    for (unsigned initialCursor : {0U, 49U, 50U}) {
      List::State state;
      state.count = initialCount;
      state.auxiliaryCursor = initialCursor;
      state.nextBitmapId = 77;
      for (auto &row : state.text)
        row.fill('x');
      List list(state);
      auto bitmapEntries = state.bitmapEntries;
      list.drawString(font, Core::Point(1, 2), "abc", 3, color);
      assert(state.bitmapEntries == bitmapEntries && state.bitmapCount == 0 &&
             state.nextBitmapId == 77);
      const auto textAfterString = state.text;
      const auto cursorAfterString = state.auxiliaryCursor;
      list.drawBitmap(3, 4, bitmap, 5, 6, 7, 8);
      assert(state.text == textAfterString &&
             state.auxiliaryCursor == cursorAfterString);
      assert(state.bitmapCount == 1 && state.nextBitmapId == 78);
      bitmapEntries = state.bitmapEntries;
      const auto countAfterBitmap = state.count;
      list.drawString(font, Core::Point(9, 10), "other", 5, color);
      assert(state.bitmapEntries == bitmapEntries && state.bitmapCount == 1 &&
             state.nextBitmapId == 78);
      if (countAfterBitmap == 50)
        assert(state.count == 50 && state.text == textAfterString);
      list.flush();
      assert(state.count == 0 && state.auxiliaryCursor == 0);
      assert(state.bitmapEntries == bitmapEntries && state.bitmapCount == 1 &&
             state.nextBitmapId == 78);
      list.drawString(font, Core::Point(1, 2), "new", 3, color);
      assert(state.count == 1 && state.auxiliaryCursor == 1 &&
             std::strcmp(state.resolveText(1), "new") == 0);
      const auto afterReuse = state.text;
      list.drawBitmap(3, 4, bitmap, 5, 6, 7, 8);
      assert(state.count == 2 && state.commands[1][0] == 7);
      assert(state.commands[1][8] == 77 && state.commands[1][9] == 0);
      assert(state.text == afterReuse && state.auxiliaryCursor == 1);
      assert(state.bitmapCount == 1 && state.nextBitmapId == 78);
      ++cases;
    }
  List first, second;
  List copy(first);
  auto member = observe(StateMember{});
  auto &firstState = first.*member;
  auto &secondState = second.*member;
  assert(firstState && secondState && firstState != secondState);
  assert(copy.*member == firstState);
  copy.drawString(font, Core::Point(1, 2), "owned", 5, color);
  first.drawBitmap(3, 4, bitmap, 5, 6, 7, 8);
  assert(firstState->count == 3 && firstState->auxiliaryCursor == 1);
  assert(firstState->bitmapCount == 1 && firstState->nextBitmapId == 101);
  assert(secondState->count == 0 && secondState->auxiliaryCursor == 0 &&
         secondState->bitmapCount == 0 && secondState->nextBitmapId == 100);
  assert(std::strcmp(firstState->resolveText(1), "owned") == 0);
  std::cout << cases
            << " mixed-capacity state isolation cases and owned/copy "
               "binding regression passed\n";
}
