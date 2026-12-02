add_executable(server_implementation_exact_lifecycle Replay.cpp)
target_link_libraries(server_implementation_exact_lifecycle PRIVATE presonus_uc)
target_compile_options(server_implementation_exact_lifecycle PRIVATE -UNDEBUG -Ulinux)
target_link_options(server_implementation_exact_lifecycle PRIVATE
  -Wl,--wrap=_ZdlPv -Wl,--wrap=_ZdlPvm -Wl,--wrap=_ZdaPv -Wl,--wrap=_ZdaPvm
  -Wl,--wrap=_ZN8Presonus2UC20ServerImplementationD0Ev
  -Wl,--wrap=_ZN8Presonus2UC20ServerImplementationD1Ev
  -Wl,--wrap=_ZN8Presonus2UC20ServerImplementationD2Ev)
file(SHA256 "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json" _server_exact_fixture_sha)
if(NOT _server_exact_fixture_sha STREQUAL "d8bd04f29bc0d5eb0823779a9081d3e1f5cd90bd854061707539cff6bf99ac60")
  message(FATAL_ERROR "server implementation exact fixture changed")
endif()
add_test(NAME server_implementation_exact_lifecycle_replay
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "${CMAKE_CURRENT_SOURCE_DIR}/check.py" portable
  "$<TARGET_FILE:server_implementation_exact_lifecycle>" "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json")
add_test(NAME server_implementation_exact_lifecycle_symbols
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "${CMAKE_CURRENT_SOURCE_DIR}/check.py" symbols
  "$<TARGET_FILE:server_implementation_exact_lifecycle>" "$<TARGET_FILE:presonus_uc>" "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json")
add_test(NAME server_implementation_exact_lifecycle_native
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "${CMAKE_CURRENT_SOURCE_DIR}/check.py" native
  "${CMAKE_CURRENT_SOURCE_DIR}/native.py" "${CMAKE_CURRENT_SOURCE_DIR}/fixtures.json")
set_tests_properties(server_implementation_exact_lifecycle_replay
  server_implementation_exact_lifecycle_symbols server_implementation_exact_lifecycle_native
  PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}")
