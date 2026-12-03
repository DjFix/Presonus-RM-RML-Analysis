# Root integration proposal only; this file has not been configured or executed.
# Retain the original sealed validation01 producers/proof unchanged.
add_executable(closure12_fxbook_c1_tests driver.cpp)
target_link_libraries(closure12_fxbook_c1_tests PRIVATE presonus::rm_components)
target_compile_options(closure12_fxbook_c1_tests PRIVATE -MD)

set(_fxbook_c1_work "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/closure12_fxbook_c1")
file(MAKE_DIRECTORY "${_fxbook_c1_work}/tmp")
add_test(NAME closure12_fxbook_c1_replay
  COMMAND "${Python3_EXECUTABLE}" -B "${CMAKE_CURRENT_SOURCE_DIR}/replay.py"
    --executable "$<TARGET_FILE:closure12_fxbook_c1_tests>"
    --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json"
    --sha256 "1a49f3cc28407c0b25bc4e928bb3d43c7cd7686b8a5050abf2e8ca948824ffff")
set_tests_properties(closure12_fxbook_c1_replay PROPERTIES
  WORKING_DIRECTORY "${_fxbook_c1_work}"
  ENVIRONMENT "TMPDIR=${_fxbook_c1_work}/tmp;TMP=${_fxbook_c1_work}/tmp;TEMP=${_fxbook_c1_work}/tmp;PYTHONDONTWRITEBYTECODE=1"
  TIMEOUT 240)
