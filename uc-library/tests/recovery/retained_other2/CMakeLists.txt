# Root-owned maintained test relocation proposal; no production CPP additions.
foreach(_kind IN ITEMS targeted daw)
  add_executable(cap60_fourth_${_kind}_destructor ${_kind}-Replay.cpp)
  target_compile_features(cap60_fourth_${_kind}_destructor PRIVATE cxx_std_20)
  target_compile_options(cap60_fourth_${_kind}_destructor PRIVATE
    -UNDEBUG -fno-rtti -fno-lto -fno-devirtualize -fno-devirtualize-speculatively -MD)
  target_link_options(cap60_fourth_${_kind}_destructor PRIVATE
    -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
endforeach()
target_link_libraries(cap60_fourth_targeted_destructor PRIVATE presonus::rm_components)
target_link_libraries(cap60_fourth_daw_destructor PRIVATE presonus::cs18_components)
set(_other2_targeted_work "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/cap60_fourth_other2/targeted")
file(MAKE_DIRECTORY "${_other2_targeted_work}/tmp")
add_test(NAME cap60_fourth_targeted_destructor_replay
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/replay.py" --kind targeted
    --executable "$<TARGET_FILE:cap60_fourth_targeted_destructor>"
    --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/targeted-fixtures.json"
    --sha256 "b0ea29d492f293f75e442d55bb9ec0fdbf8732d967f305ed01af6bd9713c8baf")
set_tests_properties(cap60_fourth_targeted_destructor_replay PROPERTIES
  WORKING_DIRECTORY "${_other2_targeted_work}"
  ENVIRONMENT "TMPDIR=${_other2_targeted_work}/tmp;TMP=${_other2_targeted_work}/tmp;TEMP=${_other2_targeted_work}/tmp;PYTHONDONTWRITEBYTECODE=1"
  TIMEOUT 120)
set(_other2_daw_work "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/cap60_fourth_other2/daw")
file(MAKE_DIRECTORY "${_other2_daw_work}/tmp")
add_test(NAME cap60_fourth_daw_destructor_replay
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/replay.py" --kind daw
    --executable "$<TARGET_FILE:cap60_fourth_daw_destructor>"
    --fixtures "${CMAKE_CURRENT_SOURCE_DIR}/daw-fixtures.json"
    --sha256 "b989d0fa4feb552b2eb9a2f687482033100c722b5bea708c5443e005bafd8d1a")
set_tests_properties(cap60_fourth_daw_destructor_replay PROPERTIES
  WORKING_DIRECTORY "${_other2_daw_work}"
  ENVIRONMENT "TMPDIR=${_other2_daw_work}/tmp;TMP=${_other2_daw_work}/tmp;TEMP=${_other2_daw_work}/tmp;PYTHONDONTWRITEBYTECODE=1"
  TIMEOUT 120)
