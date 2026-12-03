# Retained15 replay integration only. Production source partitions/public headers
# are owned by Root/integration09. No production CPP is compiled by these targets.

function(plan_final_retained_target target group source role)
  add_executable(${target} "${CMAKE_CURRENT_SOURCE_DIR}/tests/recovery/plan_final_retained_${group}/${source}")
  target_link_libraries(${target} PRIVATE ${role})
  target_compile_options(${target} PRIVATE -UNDEBUG -Ulinux -Wno-multichar -fno-lto -ffunction-sections -fdata-sections)
  target_link_options(${target} PRIVATE -fno-lto -Wl,--gc-sections)
endfunction()

plan_final_retained_target(PlanFinalRetainedDawReplay daw Replay.cpp presonus_cs18_components)
plan_final_retained_target(PlanFinalRetainedDawDispatchReplay daw DispatchReplay.cpp presonus_cs18_components)
target_compile_features(PlanFinalRetainedDawReplay PRIVATE cxx_std_17)
target_compile_features(PlanFinalRetainedDawDispatchReplay PRIVATE cxx_std_17)
target_compile_options(PlanFinalRetainedDawReplay PRIVATE -ffp-contract=off)
plan_final_retained_target(PlanFinalRetainedMappingReplay mapping Replay.cpp presonus_cs18_components)
target_compile_features(PlanFinalRetainedMappingReplay PRIVATE cxx_std_17)
target_compile_options(PlanFinalRetainedMappingReplay PRIVATE -fno-rtti)
plan_final_retained_target(PlanFinalRetainedLimiterReplay limiter Replay.cpp presonus_rm_components)
target_compile_features(PlanFinalRetainedLimiterReplay PRIVATE cxx_std_20)
target_compile_options(PlanFinalRetainedLimiterReplay PRIVATE -fno-sized-deallocation)
plan_final_retained_target(PlanFinalRetainedUcnetReplay ucnet Replay.cpp presonus_rm_components)
target_compile_features(PlanFinalRetainedUcnetReplay PRIVATE cxx_std_17)
target_compile_options(PlanFinalRetainedUcnetReplay PRIVATE -fno-rtti)

target_link_options(PlanFinalRetainedMappingReplay PRIVATE
  "-Wl,--wrap=_Znwm"
  "-Wl,--wrap=_ZdlPvm"
  "-Wl,--wrap=_ZN4Core8Portable10AliasParamC1ERKNS0_9ParamInfoEb"
  "-Wl,--wrap=_ZNK8Presonus5Panel7Control12getParameterEv"
  "-Wl,--wrap=_ZNK8Presonus5Panel7Control15getAltParameterEv"
  "-Wl,--wrap=_ZNK8Presonus5Panel7Control20getTertiaryParameterEv"
  "-Wl,--wrap=_ZN4Core8Portable10AliasParam11setOriginalEPNS0_9ParameterE"
  "-Wl,--wrap=_ZN8Presonus12MappingTable4Item13translateModeEPKc"
  "-Wl,--wrap=_ZN8Presonus12ColorMapping14enumFromStringERKN4Core11ConstStringE12RGBLedColors"
  "-Wl,--wrap=_ZN8Presonus5Panel10LEDControl8setColorE12RGBLedColors"
  "-Wl,--wrap=_ZN8Presonus5Panel10LEDControl12setBlinkModeENS1_9BlinkModeE"
  "-Wl,--wrap=_ZN8Presonus5Panel10LEDControl14setInverseModeEb"
  "-Wl,--wrap=_ZN8Presonus7Surface20SurfaceRootComponent18isTransportControlEPKc"
  "-Wl,--wrap=_ZN8Presonus7Surface20SurfaceRootComponent17isMappableControlEPKc"
)

target_link_options(PlanFinalRetainedLimiterReplay PRIVATE
  "-Wl,--wrap=_ZN8Presonus3Dsp17LimiterControllerC1Ei"
  "-Wl,--wrap=_ZN4Core8Portable9Component13addParametersEPKNS0_9ParamInfoEib"
  "-Wl,--wrap=_ZN8Presonus12DspComponent10syncValuesEb"
  "-Wl,--wrap=_ZN4Core8Portable9Parameter17setFeedbackNeededEb"
  "-Wl,--wrap=_ZN8Presonus12DspComponent13removeReadoutEPN4Core8Portable9ParameterE"
  "-Wl,--wrap=_ZdlPv"
  "-Wl,--wrap=_ZdlPvm"
)

target_link_options(PlanFinalRetainedUcnetReplay PRIVATE
  "-Wl,--wrap=_ZN8Presonus2UC12DiceEndPointC1ERNS0_15DicePacketQueueES3_"
  "-Wl,--wrap=_ZN8Presonus4NOAA8TCardSPI16registerReceiverEPNS0_14ISysexReceiverE"
  "-Wl,--wrap=_Znwm"
  "-Wl,--wrap=_ZdlPv"
  "-Wl,--wrap=_ZdlPvm"
  "-Wl,--wrap=_ZN8Presonus2UC11PacketQueueD2Ev"
)

add_test(NAME PlanFinalRetainedDawFormatting COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_daw/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedDawReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_daw/fixtures.json"
  "--fixture-sha256"
  "a64a22426bdfd477e88e209be785587763b869e33f6c445ae265e77fe1921c4e"
  "--mode"
  "formatting"
)
set_tests_properties(PlanFinalRetainedDawFormatting PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedDawLifecycle COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_daw/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedDawReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_daw/fixtures.json"
  "--fixture-sha256"
  "a64a22426bdfd477e88e209be785587763b869e33f6c445ae265e77fe1921c4e"
  "--mode"
  "lifecycle"
)
set_tests_properties(PlanFinalRetainedDawLifecycle PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedDawDispatch COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_daw/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedDawDispatchReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_daw/fixtures.json"
  "--fixture-sha256"
  "a64a22426bdfd477e88e209be785587763b869e33f6c445ae265e77fe1921c4e"
  "--mode"
  "dispatch"
)
set_tests_properties(PlanFinalRetainedDawDispatch PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedMapping COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_mapping/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedMappingReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_mapping/fixtures.json"
  "--fixture-sha256"
  "81543cf5d1261d55cf995d0b58dc5144f13995fe748d0e89328b46ad85d9e543"
)
set_tests_properties(PlanFinalRetainedMapping PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedLimiterC1 COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_limiter/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedLimiterReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_limiter/c1-fixtures.json"
  "--fixture-sha256"
  "bca19c70c35a0a58990a4d62658f57f5bd89f5f09ce833e0bb8ddfe1b5672b5e"
  "--mode"
  "c1"
)
set_tests_properties(PlanFinalRetainedLimiterC1 PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedLimiterC2 COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_limiter/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedLimiterReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_limiter/c2-fixtures.json"
  "--fixture-sha256"
  "145c6730f914c2698ce9b96950103c33b61d319844a1500dc0f177d8ff502847"
  "--mode"
  "c2"
)
set_tests_properties(PlanFinalRetainedLimiterC2 PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedLimiterD1 COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_limiter/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedLimiterReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_limiter/d1-fixtures.json"
  "--fixture-sha256"
  "bbd9f473eef5a33b3ac1b76df85e24c87ca428e92a67f00bed3e41ea068051ba"
  "--mode"
  "d1"
)
set_tests_properties(PlanFinalRetainedLimiterD1 PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

add_test(NAME PlanFinalRetainedUcnet COMMAND
  "${PRESONUS_REPOSITORY_ROOT}/uc-library/.venv/bin/python"
  "-B"
  "uc-library/tests/recovery/plan_final_retained_ucnet/check.py"
  "--executable"
  "$<TARGET_FILE:PlanFinalRetainedUcnetReplay>"
  "--fixtures"
  "uc-library/tests/recovery/plan_final_retained_ucnet/fixtures.json"
  "--fixture-sha256"
  "c0a26ce3aa79a8f41944396438f360b074960e664aa37216f2952f1a02eb21c4"
)
set_tests_properties(PlanFinalRetainedUcnet PROPERTIES WORKING_DIRECTORY "${PRESONUS_REPOSITORY_ROOT}" TIMEOUT 180)

