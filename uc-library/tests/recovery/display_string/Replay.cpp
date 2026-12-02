#include "presonus/DisplayCommandList.hpp"
#include <iostream>
#include <string>

static std::string decode(const std::string &s) {
  std::string result;
  for (std::size_t i = 0; i < s.size(); i += 2)
    result.push_back(
        static_cast<char>(std::stoul(s.substr(i, 2), nullptr, 16)));
  return result;
}
static void hex(const void *data, std::size_t n) {
  constexpr char digits[] = "0123456789abcdef";
  auto p = static_cast<const unsigned char *>(data);
  for (std::size_t i = 0; i < n; ++i)
    std::cout << digits[p[i] >> 4] << digits[p[i] & 15];
}
int main() {
  int count, cursor, length, fontNumber, x, y, r, g, b, a;
  std::string encoded;
  while (std::cin >> count >> cursor >> length >> fontNumber >> x >> y >> r >>
         g >> b >> a >> encoded) {
    Presonus::DisplayCommandList::State state;
    for (auto &command : state.commands)
      command.fill(0xa5);
    for (auto &text : state.text)
      text.fill(static_cast<char>(0xa5));
    state.count = count;
    state.auxiliaryCursor = cursor;
    Core::Portable::BitmapFont font("test", nullptr, false);
    font.setFontNumber(fontNumber);
    auto text =
        encoded == "-" ? std::string() : decode(encoded == "e" ? "" : encoded);
    Presonus::DisplayCommandList list(state);
    list.drawString(font, Core::TPoint<int>(x, y),
                    encoded == "-" ? nullptr : text.c_str(), length,
                    Core::Color(r, g, b, a));
    std::cout << state.count << ' ' << state.auxiliaryCursor << ' ';
    hex(state.commands.data(), sizeof(state.commands));
    std::cout << ' ';
    hex(state.text.data(), sizeof(state.text));
    std::cout << '\n';
    list.flush();
    if (state.count != 0 || state.auxiliaryCursor != 0)
      return 3;
    list.drawString(font, Core::TPoint<int>(x, y),
                    encoded == "-" ? nullptr : text.c_str(), length,
                    Core::Color(r, g, b, a));
    if (state.count != 1 || state.auxiliaryCursor != 1 ||
        state.commands[0][0] != 5 || state.commands[0][4] != 1)
      return 4;
    if (count < 50 && cursor < 50 &&
        state.resolveText(cursor + 1) != state.text[cursor].data())
      return 2;
  }
}
