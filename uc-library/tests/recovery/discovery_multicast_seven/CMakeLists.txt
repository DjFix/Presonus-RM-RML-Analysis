# Local test target. Root owns the parent add_subdirectory registration.
# Exactly one test source; production bodies stay in their existing common OBJECT partition.
if(BUILD_TESTING)
  add_executable(presonus_uc_discovery_multicast_replay
    Replay.cpp)
  target_link_libraries(presonus_uc_discovery_multicast_replay
    PRIVATE presonus::rm_components PresonusCore::Provider)
  target_compile_options(presonus_uc_discovery_multicast_replay PRIVATE
    -std=c++17 -frtti -UNDEBUG -Ulinux -fno-lto -ffunction-sections -fdata-sections
    -Wno-multichar -fno-fast-math -ffp-contract=off)
  target_link_options(presonus_uc_discovery_multicast_replay PRIVATE
    -Wl,--gc-sections
    -Wl,--wrap=socket
    -Wl,--wrap=close
    -Wl,--wrap=setsockopt
    -Wl,--wrap=getsockopt
    -Wl,--wrap=bind
    -Wl,--wrap=getsockname
    -Wl,--wrap=fcntl
    -Wl,--wrap=sendto
    -Wl,--wrap=recvfrom
    -Wl,--wrap=select
    -Wl,--wrap=clock_gettime
    -Wl,--wrap=getifaddrs
    -Wl,--wrap=gethostname
    -Wl,--wrap=pthread_create
    -Wl,--wrap=_ZN8Presonus2UC9EventItemD2Ev
    -Wl,--wrap=_ZdlPv
    -Wl,--wrap=_ZdlPvm
    -Wl,--wrap=_ZdaPv
)
  set(_discovery_fixture "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/discovery_multicast_seven/fixtures.json")
  file(SHA256 "${_discovery_fixture}" _discovery_fixture_sha)
  if(NOT _discovery_fixture_sha STREQUAL "40c87c974d0ea96750ccc7b3b018288881e6e0e045801c690e82136e2204fd43")
    message(FATAL_ERROR "Bound discovery/multicast fixture changed")
  endif()
  set(_discovery_packets "${PRESONUS_REPOSITORY_ROOT}/temp/recovery-work/rolling-c001-20261124/acceptance/sol61-incoming/discovery-multicast-seven01/frozen/temp/recovery-work/sqlite-issued/packet-readfreeze-sol61")
  add_test(NAME presonus_uc_discovery_multicast_replay
    COMMAND "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python" -B
      "${PRESONUS_REPOSITORY_ROOT}/uc-library/tests/recovery/discovery_multicast_seven/check.py"
      replay --task all --exe "$<TARGET_FILE:presonus_uc_discovery_multicast_replay>"
      --work-dir "${PRESONUS_REPOSITORY_ROOT}/temp/test-work/discovery_multicast_seven"
      --fixtures "${_discovery_fixture}"
      --fixture-sha256 "40c87c974d0ea96750ccc7b3b018288881e6e0e045801c690e82136e2204fd43"
      --packet-root "${_discovery_packets}")
  set_tests_properties(presonus_uc_discovery_multicast_replay PROPERTIES
    WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 300)
endif()
