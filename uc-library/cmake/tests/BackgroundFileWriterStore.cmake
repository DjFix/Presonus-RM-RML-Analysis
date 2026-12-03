# Proposed uc-library/cmake/tests/BackgroundFileWriterStore.cmake.
# Include from existing ProductionRecoveryReplays.cmake; test-only registration.
if(BUILD_TESTING)
  add_executable(background_file_writer_store_replay
    tests/recovery/background_file_writer_store/Replay.cpp)
  target_link_libraries(background_file_writer_store_replay PRIVATE presonus::rm_components)
  target_compile_features(background_file_writer_store_replay PRIVATE cxx_std_17)
  target_compile_options(background_file_writer_store_replay PRIVATE
    -UNDEBUG -fno-rtti -fno-sized-deallocation -fno-access-control -Ulinux -MD)
  add_test(NAME background_file_writer_store_provider_differential
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/background_file_writer_store/replay.py"
      --repo "${PRESONUS_REPOSITORY_ROOT}"
      --executable "$<TARGET_FILE:background_file_writer_store_replay>"
      --fixture "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/background_file_writer_store/fixtures.json"
      --fixture-sha256 b2b214b680885a8dc4d5f0d2562ff1b39fea370b91a980586d1fd361a48de90d
      --scratch "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/canonical-recovery/background-file-writer-store")
  set_tests_properties(background_file_writer_store_provider_differential PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)
endif()
