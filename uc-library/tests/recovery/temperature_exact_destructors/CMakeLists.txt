if(NOT BUILD_TESTING OR NOT PRESONUS_ENABLE_UPSTREAM_CORE)
  return()
endif()
if(NOT TARGET panel_hal_core_rtti)
  message(FATAL_ERROR "Real pinned CCL test provider required")
endif()
add_executable(recovery_temperature_exact_destructors Replay.cpp)
target_link_libraries(recovery_temperature_exact_destructors PRIVATE
  stdc++ presonus::uc $<TARGET_OBJECTS:panel_hal_core_rtti>)
target_compile_options(recovery_temperature_exact_destructors PRIVATE
  -frtti -fno-lto -fno-fast-math -ffp-contract=off -UNDEBUG)
target_link_options(recovery_temperature_exact_destructors PRIVATE
  "-Wl,--wrap=_ZN4Core8Portable9Parameter14removeObserverEPNS0_14IParamObserverE")
add_test(NAME recovery_temperature_exact_destructors
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/check.py"
    --exe "$<TARGET_FILE:recovery_temperature_exact_destructors>"
    --packet "${PRESONUS_REPOSITORY_ROOT}/evidence/recovery/2026-12-02/compiled-next-queue01/packets/temperature_destructors"
    --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/temperature-exact-destructors")
set_tests_properties(recovery_temperature_exact_destructors PROPERTIES
  WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}"
  TIMEOUT 150
  LABELS "recovery;panel;temperature;lifecycle;native")
