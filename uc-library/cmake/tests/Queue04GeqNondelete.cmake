file(MAKE_DIRECTORY "${CMAKE_BINARY_DIR}/queue04_geq_nondelete-proof")
# Proposed registration only. Root includes this fragment under existing test gate.
add_executable(queue04_geq_nondelete_replay tests/recovery/queue04_geq_nondelete/Replay.cpp)
target_link_libraries(queue04_geq_nondelete_replay PRIVATE presonus_rm_components)
target_compile_features(queue04_geq_nondelete_replay PRIVATE cxx_std_20)
target_compile_options(queue04_geq_nondelete_replay PRIVATE -fno-optimize-sibling-calls)
add_test(NAME queue04_geq_nondelete_replay COMMAND "${CMAKE_CURRENT_SOURCE_DIR}/.venv/bin/python" -B "uc-library/tests/recovery/queue04_geq_nondelete/check.py" replay --exe "$<TARGET_FILE:queue04_geq_nondelete_replay>" --out-dir "${CMAKE_BINARY_DIR}/queue04_geq_nondelete-proof" --depfile "${CMAKE_BINARY_DIR}/CMakeFiles/queue04_geq_nondelete_replay.dir/tests/recovery/queue04_geq_nondelete/Replay.cpp.o.d" --compile-directory "${CMAKE_BINARY_DIR}" --sdk-include-directory "${CMAKE_BINARY_DIR}/upstream-core/sdk/include/presonus-core-5")
set_tests_properties(queue04_geq_nondelete_replay PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 120)
set_property(TEST queue04_geq_nondelete_replay APPEND PROPERTY ENVIRONMENT
  "TMPDIR=${CMAKE_BINARY_DIR}/queue04_geq_nondelete-proof"
  "TMP=${CMAKE_BINARY_DIR}/queue04_geq_nondelete-proof"
  "TEMP=${CMAKE_BINARY_DIR}/queue04_geq_nondelete-proof")
