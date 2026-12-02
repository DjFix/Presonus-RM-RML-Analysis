add_executable(mixerbase_exact_variants Host.cpp)
target_link_libraries(mixerbase_exact_variants PRIVATE stdc++ presonus::rm_components)
target_compile_options(mixerbase_exact_variants PRIVATE -UNDEBUG -fno-rtti -fno-lto -Ulinux)
set_target_properties(mixerbase_exact_variants PROPERTIES POSITION_INDEPENDENT_CODE ON)
target_link_options(mixerbase_exact_variants PRIVATE
  -pie -fno-lto
  -Wl,--wrap=_ZN4Core8Portable13FileIOManager15addExternalTaskEPNS0_14BackgroundTaskEPKcPNS0_23FileIOCompletionHandlerEb
  -Wl,--wrap=_ZN4Core8Portable12ArchiveUtils16saveInBackgroundEPKcRKNS0_10AttributesEPNS0_23FileIOCompletionHandlerENS0_8Archiver6FormatENS0_18FileStorageContext4ModeEi)
add_test(NAME mixerbase_exact_variants
  COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
    "${CMAKE_CURRENT_SOURCE_DIR}/run.py"
    --executable "$<TARGET_FILE:mixerbase_exact_variants>"
    --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/mixerbase_exact_variants")
set_tests_properties(mixerbase_exact_variants PROPERTIES
  WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)
