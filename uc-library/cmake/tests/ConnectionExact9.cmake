# Root proposal: no production source changes or duplicate OBJECT membership.
add_executable(connection_exact9_replay tests/recovery/connection_exact9/Replay.cpp)
target_link_libraries(connection_exact9_replay PRIVATE presonus_uc)
target_link_options(connection_exact9_replay PRIVATE
  -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm)
foreach(mode IN ITEMS symbols native replay)
  add_test(NAME connection_exact9_${mode}
    COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/connection_exact9/check.py"
      ${mode} --exe "$<TARGET_FILE:connection_exact9_replay>"
      --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/connection_exact9")
  set_tests_properties(connection_exact9_${mode} PROPERTIES
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/..")
endforeach()

target_compile_options(connection_exact9_replay PRIVATE -UNDEBUG -MD)
