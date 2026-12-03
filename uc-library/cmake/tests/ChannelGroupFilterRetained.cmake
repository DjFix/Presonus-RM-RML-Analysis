# Existing production ChannelGroupFilter.cpp stays in common partition once.
set(CHANNEL_FILTER_TEST_DIR
    "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/channel_group_filter_retained")
set(CHANNEL_FILTER_DRIVER_DEP
    "${CMAKE_CURRENT_BINARY_DIR}/CMakeFiles/ChannelGroupFilterReplayDriver.dir/tests/recovery/channel_group_filter_retained/Replay.cpp.o.d")
add_library(ChannelGroupFilterReplayDriver OBJECT
    "${CHANNEL_FILTER_TEST_DIR}/Replay.cpp")
target_link_libraries(ChannelGroupFilterReplayDriver PRIVATE presonus::rm_components)
# Preserve retained provider bridge's inline/null-check behavior. This switch
# applies to the probe only; production constructor keeps throwing new[].
target_compile_options(ChannelGroupFilterReplayDriver PRIVATE
    -O3 -fno-lto -fcheck-new -MD)
foreach(role IN ITEMS cs18 rm)
    set(replay_target "ChannelGroupFilterReplay_${role}")
    set(filter_linkmap "${CMAKE_CURRENT_BINARY_DIR}/channel_filter_${role}-$<CONFIG>.map")
    add_executable(${replay_target}
        $<TARGET_OBJECTS:ChannelGroupFilterReplayDriver>)
    target_link_libraries(${replay_target} PRIVATE presonus::${role}_components)
    target_link_options(${replay_target} PRIVATE "-Wl,-Map,${filter_linkmap}")
    add_test(NAME ${replay_target}
        COMMAND "${Python3_EXECUTABLE}" -B "${CHANNEL_FILTER_TEST_DIR}/check.py" replay
        --executable $<TARGET_FILE:${replay_target}>
        --fixtures
        "${CHANNEL_FILTER_TEST_DIR}/sqlite_channel_group_filter_existing_c1ei/fixtures.json"
        "${CHANNEL_FILTER_TEST_DIR}/sqlite_channel_group_filter_existing_c2ei/fixtures.json"
        "${CHANNEL_FILTER_TEST_DIR}/sqlite_channel_group_filter_existing_setvisible/fixtures.json"
        --object $<TARGET_OBJECTS:ChannelGroupFilterReplayDriver>
        --depfile "${CHANNEL_FILTER_DRIVER_DEP}" --linkmap "${filter_linkmap}"
        --runtime "${CMAKE_CURRENT_SOURCE_DIR}/../temp/test-work/channel-group-filter-${role}")
    set_tests_properties(${replay_target} PROPERTIES
        WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}/.." TIMEOUT 180)
endforeach()
