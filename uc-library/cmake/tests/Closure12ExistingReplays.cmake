# Exact existing-code validation; no production CPP changes.
set(DATA_CHANNEL_D0_TEST_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/data_channel_deleting_destructor")
set(DATA_CHANNEL_D0_DEPFILE
    "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/DataChannelDeletingDestructorReplayDriver.dir/tests/recovery/data_channel_deleting_destructor/Replay.cpp.o.d")
set(DATA_CHANNEL_D0_LINKMAP
    "${CMAKE_CURRENT_BINARY_DIR}/data_channel_d0-$<CONFIG>.map")
add_library(DataChannelDeletingDestructorReplayDriver OBJECT
    "${DATA_CHANNEL_D0_TEST_DIR}/Replay.cpp")
target_link_libraries(DataChannelDeletingDestructorReplayDriver PRIVATE
    presonus::rm_components)
target_compile_options(DataChannelDeletingDestructorReplayDriver PRIVATE
    -O0 -fno-lto -MD)
add_executable(DataChannelDeletingDestructorReplay
    $<TARGET_OBJECTS:DataChannelDeletingDestructorReplayDriver>)
target_link_libraries(DataChannelDeletingDestructorReplay PRIVATE
    presonus::rm_components)
target_link_options(DataChannelDeletingDestructorReplay PRIVATE
    -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm
    "-Wl,-Map,${DATA_CHANNEL_D0_LINKMAP}")
# Use the repository's existing project Python executable variable if named
# differently; this snippet assumes the same Python3_EXECUTABLE convention.
add_test(NAME DataChannelDeletingDestructorReplay
    COMMAND "${Python3_EXECUTABLE}" -B
    "${DATA_CHANNEL_D0_TEST_DIR}/check.py" replay
    --executable $<TARGET_FILE:DataChannelDeletingDestructorReplay>
    --fixture "${DATA_CHANNEL_D0_TEST_DIR}/fixtures.json"
    --object $<TARGET_OBJECTS:DataChannelDeletingDestructorReplayDriver>
    --depfile "${DATA_CHANNEL_D0_DEPFILE}"
    --linkmap "${DATA_CHANNEL_D0_LINKMAP}"
    --runtime "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/data-channel-d0-canonical")
set_tests_properties(DataChannelDeletingDestructorReplay PROPERTIES
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 120)

# Proposed append to uc-library/cmake/tests/ProductionRecoveryReplays.cmake.
# Test-only registration; production CPP remains in its existing RM partition.
if(BUILD_TESTING)
  add_executable(preset_storage_handler_lifecycle
    tests/recovery/preset_storage_handler_lifecycle/Replay.cpp)
  target_link_libraries(preset_storage_handler_lifecycle PRIVATE presonus::rm_components)
  target_compile_features(preset_storage_handler_lifecycle PRIVATE cxx_std_17)
  target_compile_options(preset_storage_handler_lifecycle PRIVATE
    -UNDEBUG -fno-lto -Ulinux -O0 -g -fno-rtti -Wno-multichar -MD)
  target_link_options(preset_storage_handler_lifecycle PRIVATE
    "-Wl,-Map,${CMAKE_CURRENT_BINARY_DIR}/preset_storage_handler_lifecycle.map")
  set(_handler_fixture "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/preset_storage_handler_lifecycle/fixtures.json")
  file(SHA256 "${_handler_fixture}" _handler_fixture_sha)
  if(NOT _handler_fixture_sha STREQUAL "2b76cc853b3984e7dd06d60fce9167aa426933fa640a1821222645a6d1c2f603")
    message(FATAL_ERROR "Bound preset handler lifecycle fixture changed")
  endif()
  add_test(NAME preset_storage_handler_lifecycle_provider_differential
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/preset_storage_handler_lifecycle/replay.py"
      --executable "$<TARGET_FILE:preset_storage_handler_lifecycle>"
      --object "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_rm_objects.dir/src/Presonus/Panel/PresetComponent.cpp.o"
      --driver-object "${CMAKE_BINARY_DIR}/CMakeFiles/preset_storage_handler_lifecycle.dir/tests/recovery/preset_storage_handler_lifecycle/Replay.cpp.o"
      --integration "${PRESONUS_REPOSITORY_ROOT}/uc-library/validation/integration.json"
      --fixtures "${_handler_fixture}"
      --fixtures-sha256 2b76cc853b3984e7dd06d60fce9167aa426933fa640a1821222645a6d1c2f603
      --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/canonical-recovery/preset-storage-handler-lifecycle.json")
  set_tests_properties(preset_storage_handler_lifecycle_provider_differential PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)
endif()

# Proposal only. Root relocates these files with hashes to maintained test paths.
set(_delegate_test "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/mixer_delegate_defaults_exact")
add_executable(mixer_delegate_defaults_exact "${_delegate_test}/Replay.cpp")
target_compile_options(mixer_delegate_defaults_exact PRIVATE -O0 -UNDEBUG -Ulinux -fno-inline -fno-lto)
target_link_libraries(mixer_delegate_defaults_exact PRIVATE presonus::rm_components)
add_test(NAME mixer_delegate_defaults_exact
  COMMAND "${Python3_EXECUTABLE}" -B "${_delegate_test}/canonical_check.py"
    --exe "$<TARGET_FILE:mixer_delegate_defaults_exact>"
    --object "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/mixer_delegate_defaults_exact.dir/tests/recovery/mixer_delegate_defaults_exact/Replay.cpp.o"
    --fixture "${_delegate_test}/native-observations.json"
    --fixture-sha256 e3e6b42c862e1a449e64032d059f646894e16471f5d7a87c739a55bef1f45948
    --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/mixer_delegate_defaults_exact")
# Adapter creates a unique receipt directory for every invocation.
# Adapter refuses an existing output. Root owns canonical compile/link closure,
# full integration and readiness; this fixture-only replay is not admission.

# Proposed insertion in uc-library canonical CMake, for Root integration only.
# Retain the single existing production source partition; no production CPP added.
add_executable(FocusD1Replay tests/recovery/FocusD1Replay.cpp)
target_link_libraries(FocusD1Replay PRIVATE presonus_cs18_components)
target_compile_options(FocusD1Replay PRIVATE -UNDEBUG -O0 -g -fno-inline -fno-rtti)
target_link_options(FocusD1Replay PRIVATE
  -Wl,--wrap=_ZN4Core8Portable7ControlD2Ev
  -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
add_test(NAME FocusD1Replay
  COMMAND "${Python3_EXECUTABLE}" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/focus_d1/replay.py"
    --executable "$<TARGET_FILE:FocusD1Replay>"
    --oracle "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/focus_d1/fixtures.json"
    --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/focus-d1")
set_tests_properties(FocusD1Replay PROPERTIES
  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)

add_subdirectory(tests/recovery/closure12_fxbook_c1)
