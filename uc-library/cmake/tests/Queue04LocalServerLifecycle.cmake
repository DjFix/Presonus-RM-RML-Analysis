# Root-owned insertion proposal. Adds only a test target; production unchanged.
add_executable(queue04_local_server_lifecycle_replay
  tests/recovery/queue04_local_server_lifecycle/Replay.cpp)
target_compile_options(queue04_local_server_lifecycle_replay PRIVATE
  -O0 -fno-lto -fno-pie)
target_link_options(queue04_local_server_lifecycle_replay PRIVATE -no-pie)
target_link_libraries(queue04_local_server_lifecycle_replay PRIVATE presonus_uc)
set(_local_lifecycle_dir ${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/queue04_local_server_lifecycle)
set(_local_lifecycle_tmp ${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/queue04-local-server-lifecycle)
# Root creates this directory before CTest (environment temp variables require it).
file(MAKE_DIRECTORY ${_local_lifecycle_tmp})
add_test(NAME queue04_local_server_lifecycle_replay
  COMMAND ${CMAKE_COMMAND} -E env
    TMPDIR=${_local_lifecycle_tmp} TMP=${_local_lifecycle_tmp} TEMP=${_local_lifecycle_tmp}
    PYTHONDONTWRITEBYTECODE=1
    ${Python3_EXECUTABLE} -B ${_local_lifecycle_dir}/canonical_replay.py
    --repository ${CMAKE_CURRENT_SOURCE_DIR}/..
    --exe $<TARGET_FILE:queue04_local_server_lifecycle_replay>
    --fixtures ${_local_lifecycle_dir}/fixtures.json
    --dependencies ${_local_lifecycle_dir}/dependencies.json
    --out ${_local_lifecycle_tmp})
set_tests_properties(queue04_local_server_lifecycle_replay PROPERTIES
  WORKING_DIRECTORY ${CMAKE_CURRENT_SOURCE_DIR}/.. RUN_SERIAL TRUE)
