# Existing ChannelDCAComponent.cpp remains in its one existing RM partition.
add_executable(ChannelDCARetainedReplay
  tests/recovery/channel_dca_retained/Replay.cpp)
target_link_libraries(ChannelDCARetainedReplay PRIVATE presonus::rm_components)
target_compile_options(ChannelDCARetainedReplay PRIVATE -O0 -fno-lto -fno-rtti)
add_test(NAME ChannelDCARetainedReplay
  COMMAND "${Python3_EXECUTABLE}" -B
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/channel_dca_retained/check.py" replay
  --executable $<TARGET_FILE:ChannelDCARetainedReplay>
  --fixtures
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/channel_dca_retained/sqlite03_channeldcacomponent_add_master/fixtures.json"
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/channel_dca_retained/sqlite03_channeldcacomponent_remove_master/fixtures.json"
  "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/channel_dca_retained/sqlite03_channeldcacomponent_on_dca_change/fixtures.json"
  --runtime "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/channel-dca-retained")
set_tests_properties(ChannelDCARetainedReplay PROPERTIES
  WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)
# Root retains full production MD/archive/linkmap/compile-once proof and exact
# call-relocation checks in local acceptance. This target adds no production CPP.
