# Accepted original-entry observations reused verbatim; no native recapture.
if(BUILD_TESTING AND PRESONUS_ENABLE_UPSTREAM_CORE)
  add_executable(FatChannelClipboardThreeReplay Replay.cpp)
  target_compile_features(FatChannelClipboardThreeReplay PRIVATE cxx_std_17)
  target_compile_options(FatChannelClipboardThreeReplay PRIVATE -UNDEBUG -Ulinux -fno-rtti)
  target_link_libraries(FatChannelClipboardThreeReplay PRIVATE presonus::cs18_components PresonusCore::Provider)
  set(_clipboard_three_dir "${CMAKE_CURRENT_SOURCE_DIR}")
  # FIXTURE-BINDINGS.json checks exact accepted Replay/oracle/originals/fixtures
  # at test execution; configure additionally pins the manifest itself.
  file(SHA256 "${_clipboard_three_dir}/FIXTURE-BINDINGS.json" _clipboard_three_sha)
  if(NOT _clipboard_three_sha STREQUAL "4c848b02b38c5c4a9c0ec2ea4681688fd65786a516a9711febebc90a9f12fe95")
    message(FATAL_ERROR "Clipboard3 accepted fixture bindings changed")
  endif()
  add_test(NAME FatChannelClipboardThreeNativeFixture25
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${_clipboard_three_dir}/check.py"
      --exe "$<TARGET_FILE:FatChannelClipboardThreeReplay>"
      --archive "$<TARGET_FILE:presonus_cs18_components>"
      --build "${CMAKE_BINARY_DIR}"
      --elf "${PRESONUS_REPOSITORY_ROOT}/rootfs/CS18_v13840/home/root/surface"
      --out "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/fat_channel_clipboard_three/native-fixture25.json")
  set_tests_properties(FatChannelClipboardThreeNativeFixture25 PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)
endif()
