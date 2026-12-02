# Accepted existing DigitalPotControl D1 validation; production sources unchanged.
if(BUILD_TESTING)
  file(MAKE_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}/temp/recovery-work/queue04-digital-pot-d1-canonical/tmp")
  add_library(Queue04DigitalPotD1ReplayObjects OBJECT tests/recovery/queue04_digital_pot_d1/Replay.cpp)
  target_link_libraries(Queue04DigitalPotD1ReplayObjects PRIVATE presonus::uc)
  target_compile_options(Queue04DigitalPotD1ReplayObjects PRIVATE -fno-rtti -fno-sized-deallocation -fno-lto -Ulinux)
  add_executable(Queue04DigitalPotD1Replay $<TARGET_OBJECTS:Queue04DigitalPotD1ReplayObjects>)
  target_link_libraries(Queue04DigitalPotD1Replay PRIVATE presonus::uc)
  file(SHA256 "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/queue04_digital_pot_d1/fixtures.json" _queue04_digital_pot_d1_fixture_sha)
  if(NOT _queue04_digital_pot_d1_fixture_sha STREQUAL "3c80dcac8e19de49f54b115b36a64273a2eeb7779b0aaa17fbf261676f47deb9")
    message(FATAL_ERROR "Accepted queue04 DigitalPot D1 fixture changed")
  endif()
  add_test(NAME queue04_digital_pot_d1_replay
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      uc-library/tools/recovery/queue04_digital_pot_d1.py replay
      --exe "$<TARGET_FILE:Queue04DigitalPotD1Replay>"
      --object "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/surface_panel/DigitalPotControl.cpp.o"
      --test-object "$<TARGET_OBJECTS:Queue04DigitalPotD1ReplayObjects>"
      --fixture uc-library/tests/recovery/queue04_digital_pot_d1/fixtures.json
      --provider-manifest uc-library/tests/recovery/queue04_digital_pot_d1/providers.json
      --depfile "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/surface_panel/DigitalPotControl.cpp.o.d"
      --depfile "${CMAKE_BINARY_DIR}/CMakeFiles/presonus_common_objects.dir/src/Presonus/Panel/control.cpp.o.d"
      --depfile "$<TARGET_OBJECTS:Queue04DigitalPotD1ReplayObjects>.d"
      --core-provenance "${CMAKE_BINARY_DIR}/upstream-core/sdk/share/presonus-core-5/provenance.json"
      --compile-directory "${CMAKE_BINARY_DIR}"
      --proof-out temp/test-work/queue04-digital-pot-d1/canonical-proof.json)
  set_tests_properties(queue04_digital_pot_d1_replay PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}"
    ENVIRONMENT "PYTHONDONTWRITEBYTECODE=1;TMPDIR=${PRESONUS_REPOSITORY_ROOT}/temp/recovery-work/queue04-digital-pot-d1-canonical/tmp;TMP=${PRESONUS_REPOSITORY_ROOT}/temp/recovery-work/queue04-digital-pot-d1-canonical/tmp;TEMP=${PRESONUS_REPOSITORY_ROOT}/temp/recovery-work/queue04-digital-pot-d1-canonical/tmp")
endif()
