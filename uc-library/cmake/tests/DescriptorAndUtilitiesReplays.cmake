if(BUILD_TESTING AND PRESONUS_ENABLE_UPSTREAM_CORE)
  add_subdirectory(tests/recovery/fat_channel_clipboard_three)
  add_executable(root_descriptor_engine_replay
    tests/recovery/root_descriptor_engine/Replay.cpp)
  target_link_libraries(root_descriptor_engine_replay PRIVATE presonus_uc)
  target_compile_features(root_descriptor_engine_replay PRIVATE cxx_std_17)
  target_compile_options(root_descriptor_engine_replay PRIVATE -Ulinux -fno-sized-deallocation -MD)
  target_link_options(root_descriptor_engine_replay PRIVATE
    -Wl,--wrap=_ZdlPv -Wl,--wrap=_Znam
    "-Wl,-Map,${CMAKE_BINARY_DIR}/root_descriptor_engine_replay.map")
  foreach(mode IN ITEMS symbols replay native)
    add_test(NAME root_descriptor_engine_${mode}
      COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
        "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/root_descriptor_engine/check.py"
        ${mode} --exe "$<TARGET_FILE:root_descriptor_engine_replay>"
        --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/root_descriptor_engine/${mode}")
    set_tests_properties(root_descriptor_engine_${mode} PROPERTIES
      WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")
  endforeach()

  add_executable(SurfaceUtilitiesD0Replay tests/recovery/surface_utilities_d0/Replay.cpp)
  target_link_libraries(SurfaceUtilitiesD0Replay PRIVATE presonus_cs18_components)
  target_compile_features(SurfaceUtilitiesD0Replay PRIVATE cxx_std_17)
  target_compile_options(SurfaceUtilitiesD0Replay PRIVATE -fno-rtti -UNDEBUG -MD)
  target_link_options(SurfaceUtilitiesD0Replay PRIVATE
    "-Wl,-Map,${CMAKE_BINARY_DIR}/SurfaceUtilitiesD0Replay.map")
  add_test(NAME surface_utilities_d0_replay
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      uc-library/tests/recovery/surface_utilities_d0/check.py
      --exe "$<TARGET_FILE:SurfaceUtilitiesD0Replay>"
      --fixtures uc-library/tests/recovery/surface_utilities_d0/fixtures.json
      --bindings uc-library/tests/recovery/surface_utilities_d0/bindings.json
      --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/surface_utilities_d0/receipt.json")
  set_tests_properties(surface_utilities_d0_replay PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")
endif()
