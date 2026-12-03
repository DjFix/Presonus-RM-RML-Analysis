# Root integrates; ServerComponent.cpp remains in its existing common OBJECT unit.
add_executable(server_component_exact10_replay
  tests/recovery/server_component_exact10/Replay.cpp)
target_link_libraries(server_component_exact10_replay PRIVATE presonus_uc)
target_compile_options(server_component_exact10_replay PRIVATE
  -fno-rtti -fno-sized-deallocation)
foreach(mode IN ITEMS symbols native replay)
  add_test(NAME server_component_exact10_${mode}
    COMMAND "${Python3_EXECUTABLE}" -B
      "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/server_component_exact10/check.py"
      ${mode} --exe "$<TARGET_FILE:server_component_exact10_replay>"
      --out "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/server_component_exact10")
  set_tests_properties(server_component_exact10_${mode} PROPERTIES
    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/..")
endforeach()

target_compile_options(server_component_exact10_replay PRIVATE -UNDEBUG -MD)
