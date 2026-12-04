#include "presonus/mixer/MixerComponentBase.hpp"
#include "presonus/panel/PresetNameManager.hpp"
#include <cstring>
#include <iostream>
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  const char *input = std::strcmp(argv[1], "__NULL__") == 0 ? nullptr : argv[1];
  // Exercise the real singleton's lazy initialization before registrations.
  Presonus::Mixer::MixerComponentBase mixer;
  std::cout << mixer.findLocalFile(Core::ConstString(input)).str() << '\n';
  auto &manager = Presonus::Panel::PresetNameManager::instance();
  manager.registerPresetType("channel", 'c', argv[2], 0, 0, nullptr, 0);
  manager.registerPresetType("scene", 's', "/home/root/scenes/", 0, 0, nullptr,
                             0);
  std::cout << mixer.findLocalFile(Core::ConstString(input)).str() << '\n';
  std::cout << manager.countCaches() << '\n';
}
