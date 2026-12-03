# Exact RM constructor validation; no production source copies or archive facade bodies.
if(BUILD_TESTING AND PRESONUS_ENABLE_UPSTREAM_CORE)
  set(_pan_rm_fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/pan_meter_rm_constructor/fixtures.json")
  file(SHA256 "${_pan_rm_fixture}" _pan_rm_fixture_sha)
  if(NOT _pan_rm_fixture_sha STREQUAL "f5a6530e97d73b739bec12cedcc16fb644e6b470d745b89355d3594773d3425f")
    message(FATAL_ERROR "RM constructor fixture changed; regenerate native evidence and proof")
  endif()
  add_executable(PanMeterRmConstructorReplay tests/recovery/pan_meter_rm_constructor/Replay.cpp)
  target_compile_features(PanMeterRmConstructorReplay PRIVATE cxx_std_17)
  target_compile_options(PanMeterRmConstructorReplay PRIVATE -UNDEBUG -Ulinux -fno-inline)
  target_link_libraries(PanMeterRmConstructorReplay PRIVATE presonus::uc)
  set(_pan_rm_scratch "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/pan-meter-rm-constructors")
  file(MAKE_DIRECTORY "${_pan_rm_scratch}")
  add_test(NAME pan_meter_rm_constructors
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/pan_meter_rm_constructor/replay.py"
      --exe "$<TARGET_FILE:PanMeterRmConstructorReplay>"
      --fixture "${_pan_rm_fixture}"
      --out "${_pan_rm_scratch}/canonical-receipt.json")
  set_tests_properties(pan_meter_rm_constructors PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}"
    TIMEOUT 120
    LABELS "recovery;panel;rm;constructors"
    ENVIRONMENT "TMPDIR=${_pan_rm_scratch};TMP=${_pan_rm_scratch};TEMP=${_pan_rm_scratch};PYTHONDONTWRITEBYTECODE=1")
  unset(_pan_rm_fixture)
  unset(_pan_rm_fixture_sha)
  unset(_pan_rm_scratch)
endif()
