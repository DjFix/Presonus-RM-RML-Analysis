# Proposal only: Root must apply, configure, build and run fresh canonical gates.
if(BUILD_TESTING AND PRESONUS_ENABLE_UPSTREAM_CORE)
  file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/canonical-link-provenance")
  foreach(_storage7_target storage_findlocal02_replay storage_remaining602_replay)
    if(_storage7_target STREQUAL "storage_findlocal02_replay")
      set(_storage7_source tests/storage_findlocal02_replay.cpp)
    else()
      set(_storage7_source tests/storage_remaining602_replay.cpp)
    endif()
    add_executable(${_storage7_target} ${_storage7_source})
    target_compile_features(${_storage7_target} PRIVATE cxx_std_20)
    target_compile_options(${_storage7_target} PRIVATE -UNDEBUG -Ulinux -O0 -fno-lto -ffunction-sections -fdata-sections -MD)
    target_link_libraries(${_storage7_target} PRIVATE presonus::rm_components PresonusCore::Provider presonus_private_glibc29 ${CMAKE_DL_LIBS})
    target_link_options(${_storage7_target} PRIVATE -fno-lto -Wl,--gc-sections "-Wl,-Map=${CMAKE_CURRENT_BINARY_DIR}/canonical-link-provenance/${_storage7_target}.map")
  endforeach()
  target_link_options(storage_remaining602_replay PRIVATE
    "-Wl,--wrap=remove"
    "-Wl,--wrap=_ZN8Presonus5Mixer14MixerComponent9getFilterENS0_18MixerComponentBase6FilterEPN4Core8Portable9ComponentE"
    "-Wl,--wrap=_ZN8Presonus2UC20ServerImplementation13sendToClientsERNS0_5EventEi"
    "-Wl,--wrap=_ZN8Presonus5Mixer17AVBCascadeManager12presetStoredEPKci"
    "-Wl,--wrap=_ZN8Presonus5Panel15PresetNameCache13parseFileNameERKN4Core8Portable8FileNameERNS2_13CStringBufferILi64EEERNS7_ILi32EEERi"
    "-Wl,--wrap=_ZN8Presonus5Panel15PresetNameCache11cachePresetEPKcS3_i"
    "-Wl,--wrap=_ZN4Core8Portable9FileUtils10deleteFileEPKc"
    "-Wl,--wrap=_ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_8Archiver6FormatENS0_18FileStorageContext4ModeEi"
    "-Wl,--wrap=_ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb"
    "-Wl,--wrap=_ZN4Core8Portable12ArchiveUtils10saveToFileEPKcRKNS0_10AttributesENS0_8Archiver6FormatEPNS0_18FileStorageContextEi"
  )
  set(_storage7_adapter "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/storage7/run.py")
  add_test(NAME storage7_findlocal COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${_storage7_adapter}" --group findlocal --executable "$<TARGET_FILE:storage_findlocal02_replay>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/storage7/findlocal-fixtures.json" --fixture-sha256 b0fc63ec307b9c7bb92b7cc9ee2b37dc48ab10710f52f8cc54995dd5eeb87cb5)
  set_tests_properties(storage7_findlocal PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" RUN_SERIAL TRUE TIMEOUT 300 LABELS "storage7;bounded-source-port")
  add_test(NAME storage7_storage6 COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${_storage7_adapter}" --group storage6 --executable "$<TARGET_FILE:storage_remaining602_replay>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/storage7/storage6-fixtures.json" --fixture-sha256 7b7bc5785b31ace45c837384c15697510613e68af80c78ae21e5a760bf523e7d)
  set_tests_properties(storage7_storage6 PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" RUN_SERIAL TRUE TIMEOUT 300 LABELS "storage7;bounded-source-port")
  add_test(NAME storage7_providers COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B "${_storage7_adapter}" --group providers --executable "$<TARGET_FILE:storage_remaining602_replay>" --fixture "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/storage7/storage6-fixtures.json" --fixture-sha256 7b7bc5785b31ace45c837384c15697510613e68af80c78ae21e5a760bf523e7d)
  set_tests_properties(storage7_providers PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" RUN_SERIAL TRUE TIMEOUT 300 LABELS "storage7;bounded-source-port")
endif()
