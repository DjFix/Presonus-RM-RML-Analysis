# Proposed new uc-library/cmake/tests/RetainedSmall5Replays.cmake.
# Root adds this isolated module to the existing test-only include chain.

add_executable(RetainedFindFilterReplay tests/recovery/sqlite_focus_find_filter_ctor_c1/Replay.cpp)
target_link_libraries(RetainedFindFilterReplay PRIVATE presonus::cs18_components)
target_compile_features(RetainedFindFilterReplay PRIVATE cxx_std_20)
target_compile_options(RetainedFindFilterReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-devirtualize -fno-inline -Ulinux -Wno-multichar -MD)
add_test(NAME RetainedFindFilterReplay
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/retained_small5/replay.py"
    --group focus --executable "$<TARGET_FILE:RetainedFindFilterReplay>"
    --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/sqlite_focus_find_filter_ctor_c1/fixtures.json"
    --fixture-sha ca0263f22483f5798549288dffe069e914387434d21ac5de3a1922d88013b026
    --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/retained-small5")
set_tests_properties(RetainedFindFilterReplay PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)

add_executable(RetainedMixerReleaseClientReplay tests/recovery/sqlite_mixer_application_release_client/Replay.cpp)
target_link_libraries(RetainedMixerReleaseClientReplay PRIVATE presonus::rm_components)
target_compile_features(RetainedMixerReleaseClientReplay PRIVATE cxx_std_20)
target_compile_options(RetainedMixerReleaseClientReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-devirtualize -fno-inline -Ulinux -Wno-multichar -MD)
target_link_options(RetainedMixerReleaseClientReplay PRIVATE -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
add_test(NAME RetainedMixerReleaseClientReplay
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/retained_small5/replay.py"
    --group release --executable "$<TARGET_FILE:RetainedMixerReleaseClientReplay>"
    --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/sqlite_mixer_application_release_client/fixtures.json"
    --fixture-sha 3dcc451114556513f3e60a17eee26814946d865598d87c790edc7a49a57227ec
    --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/retained-small5")
set_tests_properties(RetainedMixerReleaseClientReplay PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)

add_executable(RetainedMixerGetFilterReplay tests/recovery/MixerGetFilterReplay.cpp)
target_link_libraries(RetainedMixerGetFilterReplay PRIVATE presonus::rm_components)
target_compile_features(RetainedMixerGetFilterReplay PRIVATE cxx_std_20)
target_compile_options(RetainedMixerGetFilterReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-devirtualize -fno-inline -Ulinux -Wno-multichar -MD)
target_link_options(RetainedMixerGetFilterReplay PRIVATE -Wl,--wrap=_ZNK4Core8Portable9Component17getParameterByTagEi)
add_test(NAME RetainedMixerGetFilterReplay
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/retained_small5/replay.py"
    --group filter --executable "$<TARGET_FILE:RetainedMixerGetFilterReplay>"
    --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/mixer_get_filter/fixtures.json"
    --fixture-sha 7da312604057496881c4b46855fcaefeb7396b8610431deb9398235055d9d56b
    --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/retained-small5")
set_tests_properties(RetainedMixerGetFilterReplay PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)

add_executable(RetainedSLReverbUpdatesReplay tests/recovery/sqlite02_slreverbcontroller_do_updates/Replay.cpp)
target_link_libraries(RetainedSLReverbUpdatesReplay PRIVATE presonus::rm_components)
target_compile_features(RetainedSLReverbUpdatesReplay PRIVATE cxx_std_20)
target_compile_options(RetainedSLReverbUpdatesReplay PRIVATE -UNDEBUG -fno-rtti -fno-lto -fno-devirtualize -fno-inline -Ulinux -Wno-multichar -MD)
add_test(NAME RetainedSLReverbUpdatesReplay
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/retained_small5/replay.py"
    --group reverb --executable "$<TARGET_FILE:RetainedSLReverbUpdatesReplay>"
    --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/sqlite02_slreverbcontroller_do_updates/fixtures.json"
    --fixture-sha c76175b23bcb19f7d517fe5a29ca613856a1b9dd66a37e1ec42804bcea41a368
    --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/retained-small5")
set_tests_properties(RetainedSLReverbUpdatesReplay PROPERTIES WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)
